-- Parse the three deliberately narrow synthetic row formats. Invalid payloads
-- return NULL so staging can report the error without aborting a whole run.
CREATE FUNCTION raw.parse_synthetic_payload(source_format text, payload jsonb)
RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE AS $$
DECLARE
    field_names text[] := ARRAY['course_code', 'course_name', 'section_code', 'faculty_id',
                                'room_id', 'delivery_mode', 'start_time', 'end_time'];
    values_array text[];
    field_name text;
    source_xml xml;
    xml_cells xml[];
    cell_value text;
    result jsonb := '{}'::jsonb;
    i integer;
BEGIN
    IF source_format = 'json_table' THEN
        IF jsonb_typeof(payload->'cells') IS DISTINCT FROM 'object' THEN
            RETURN NULL;
        END IF;
        FOREACH field_name IN ARRAY field_names LOOP
            IF (payload->'cells') ? field_name
               AND jsonb_typeof((payload->'cells')->field_name) NOT IN ('string', 'null') THEN
                RETURN NULL;
            END IF;
        END LOOP;
        RETURN payload->'cells';
    ELSIF source_format = 'plain_text' THEN
        IF jsonb_typeof(payload->'text') IS DISTINCT FROM 'string' THEN
            RETURN NULL;
        END IF;
        values_array := string_to_array(payload->>'text', E'\t');
        IF cardinality(values_array) IS DISTINCT FROM 8 THEN
            RETURN NULL;
        END IF;
    ELSIF source_format = 'html_table' THEN
        IF jsonb_typeof(payload->'html') IS DISTINCT FROM 'string'
           OR payload->>'html' !~ '^<tr>.*</tr>$'
           OR payload->>'html' ~ '<[!?]' THEN
            RETURN NULL;
        END IF;
        BEGIN
            source_xml := xmlparse(document (payload->>'html'));
            xml_cells := xpath('/tr/td', source_xml);
            IF cardinality(xml_cells) <> 8
               OR cardinality(xpath('/tr/*[not(self::td)] | /tr/td/* | /tr/@* | /tr/td/@* | /tr/text()[normalize-space()]', source_xml)) <> 0 THEN
                RETURN NULL;
            END IF;
            values_array := ARRAY[]::text[];
            FOR i IN 1..8 LOOP
                SELECT value INTO cell_value FROM xmltable('/td' PASSING xml_cells[i]
                    COLUMNS value text PATH 'string(.)');
                values_array := array_append(values_array, coalesce(cell_value, ''));
            END LOOP;
        EXCEPTION WHEN data_exception THEN
            RETURN NULL;
        END;
    ELSE
        RETURN NULL;
    END IF;
    FOR i IN 1..8 LOOP
        result := result || jsonb_build_object(field_names[i], values_array[i]);
    END LOOP;
    RETURN result;
END;
$$;
