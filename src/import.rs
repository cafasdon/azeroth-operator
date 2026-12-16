//! Parse our narrow SavedVariables wire format as data, never Lua code.
use crate::{MAX_BYTES, Snapshot};
use anyhow::{Result, ensure};
use serde::de::{self, Deserialize, DeserializeSeed, Visitor};
use serde_json::Value;
use std::{io::Read, path::Path};
const WIRE_LIMIT: u64 = MAX_BYTES * 2 + 32768;
const MAX_JSON_DEPTH: usize = 32;

fn is_ascii_ws(byte: u8) -> bool {
    matches!(byte, b' ' | b'\t' | b'\r' | b'\n')
}

fn trim_ascii_start(text: &str) -> &str {
    text.trim_start_matches(|c: char| matches!(c, ' ' | '\t' | '\r' | '\n'))
}

fn trim_ascii(text: &str) -> &str {
    text.trim_matches(|c: char| matches!(c, ' ' | '\t' | '\r' | '\n'))
}

struct StrictValue {
    depth: usize,
}

impl<'de> DeserializeSeed<'de> for StrictValue {
    type Value = Value;

    fn deserialize<D: de::Deserializer<'de>>(
        self,
        deserializer: D,
    ) -> std::result::Result<Self::Value, D::Error> {
        deserializer.deserialize_any(self)
    }
}

impl<'de> Visitor<'de> for StrictValue {
    type Value = Value;

    fn expecting(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("a valid JSON value")
    }

    fn visit_bool<E: de::Error>(self, value: bool) -> std::result::Result<Value, E> {
        Ok(Value::Bool(value))
    }

    fn visit_i64<E: de::Error>(self, value: i64) -> std::result::Result<Value, E> {
        Ok(Value::Number(value.into()))
    }

    fn visit_u64<E: de::Error>(self, value: u64) -> std::result::Result<Value, E> {
        Ok(Value::Number(value.into()))
    }

    fn visit_f64<E: de::Error>(self, value: f64) -> std::result::Result<Value, E> {
        if !value.is_finite() {
            return Err(E::custom("Non-finite float"));
        }
        serde_json::Number::from_f64(value)
            .map(Value::Number)
            .ok_or_else(|| E::custom("Non-finite float"))
    }

    fn visit_str<E: de::Error>(self, value: &str) -> std::result::Result<Value, E> {
        Ok(Value::String(value.to_owned()))
    }

    fn visit_string<E: de::Error>(self, value: String) -> std::result::Result<Value, E> {
        Ok(Value::String(value))
    }

    fn visit_none<E: de::Error>(self) -> std::result::Result<Value, E> {
        Ok(Value::Null)
    }

    fn visit_unit<E: de::Error>(self) -> std::result::Result<Value, E> {
        Ok(Value::Null)
    }

    fn visit_seq<A: de::SeqAccess<'de>>(
        self,
        mut seq: A,
    ) -> std::result::Result<Value, A::Error> {
        if self.depth >= MAX_JSON_DEPTH {
            return Err(de::Error::custom("JSON nesting exceeds depth limit"));
        }
        let mut items = Vec::new();
        while let Some(item) = seq.next_element_seed(StrictValue {
            depth: self.depth + 1,
        })? {
            items.push(item);
        }
        Ok(Value::Array(items))
    }

    fn visit_map<A: de::MapAccess<'de>>(
        self,
        mut map: A,
    ) -> std::result::Result<Value, A::Error> {
        if self.depth >= MAX_JSON_DEPTH {
            return Err(de::Error::custom("JSON nesting exceeds depth limit"));
        }
        let mut object = serde_json::Map::new();
        while let Some(key) = map.next_key::<String>()? {
            if object.contains_key(&key) {
                return Err(de::Error::custom("Duplicate JSON object key"));
            }
            let value = map.next_value_seed(StrictValue {
                depth: self.depth + 1,
            })?;
            object.insert(key, value);
        }
        Ok(Value::Object(object))
    }
}

fn export_assignment(text: &str) -> Result<&str> {
    let mut remaining = text;
    let mut export = None;
    let mut receipts_seen = false;
    while !trim_ascii(remaining).is_empty() {
        let (name, rest) = trim_ascii_start(remaining)
            .split_once('=')
            .ok_or_else(|| anyhow::anyhow!("Expected assignment"))?;
        let name = trim_ascii(name);
        let rest = trim_ascii_start(rest);
        if name == "AzerothOperatorOperations"
            && let Some(tail) = rest.strip_prefix("nil")
        {
            ensure!(
                !receipts_seen && (tail.is_empty() || is_ascii_ws(tail.as_bytes()[0])),
                "Invalid empty receipt checkpoint"
            );
            receipts_seen = true;
            remaining = tail;
            continue;
        }
        let rest = rest
            .strip_prefix('"')
            .ok_or_else(|| anyhow::anyhow!("Expected quoted data"))?;
        let (value, rest) = rest
            .split_once('"')
            .ok_or_else(|| anyhow::anyhow!("Unterminated data"))?;
        ensure!(
            !value.bytes().any(|b| b == b'\\' || b.is_ascii_control()),
            "Invalid character in quoted data"
        );
        ensure!(
            rest.is_empty() || is_ascii_ws(rest.as_bytes()[0]),
            "Expected whitespace or end of file after quoted data"
        );
        match name {
            "AzerothOperatorExport" => {
                ensure!(export.is_none(), "Duplicate export");
                export = Some(value);
            }
            "AzerothOperatorOperations" => {
                ensure!(
                    !receipts_seen && value.len() <= 16384,
                    "Invalid receipt checkpoint"
                );
                receipts_seen = true;
                let mut ids = std::collections::HashSet::new();
                if !value.is_empty() {
                    ensure!(value.ends_with(';'), "Invalid receipt terminator");
                    for row in value[..value.len() - 1].split(';') {
                        let fields: Vec<_> = row.split(':').collect();
                        ensure!(fields.len() == 3, "Invalid receipt row");
                        ensure!(
                            fields[0].len() == 64
                                && fields[0]
                                    .bytes()
                                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
                                && ids.insert(fields[0]),
                            "Invalid receipt identity"
                        );
                        ensure!(
                            matches!(
                                fields[1],
                                "applied"
                                    | "outcome_unknown"
                                    | "copied_source_removal_unconfirmed"
                                    | "already_selected"
                            ) && matches!(
                                fields[2],
                                "create"
                                    | "edit"
                                    | "delete"
                                    | "move"
                                    | "set_binding"
                                    | "equip_bag_item"
                                    | "move_bag_item"
                                    | "split_bag_item"
                                    | "load_talent_config"
                                    | "create_talent_config"
                                    | "import_talent_config"
                                    | "rename_talent_config"
                                    | "delete_talent_config"
                                    | "move_action_slot"
                                    | "copy_action_slot"
                                    | "swap_bag_items"
                                    | "modify_equipment_set"
                                    | "delete_equipment_set"
                                    | "use_equipment_set"
                                    | "assign_equipment_set_spec"
                                    | "unassign_equipment_set_spec"
                                    | "create_equipment_set"
                                    | "save_equipment_set"
                            ),
                            "Invalid receipt result"
                        );
                        ensure!(ids.len() <= 128, "Too many receipts");
                    }
                }
            }
            _ => anyhow::bail!("Unknown assignment"),
        }
        remaining = rest;
    }
    export.ok_or_else(|| anyhow::anyhow!("Missing export"))
}

pub fn import_file(path: &Path) -> Result<Snapshot> {
    import_reader(crate::open_ordinary_single_link(path)?.0)
}

pub fn import_reader(reader: impl Read) -> Result<Snapshot> {
    let mut raw = Vec::new();
    reader.take(WIRE_LIMIT + 1).read_to_end(&mut raw)?;
    decode(&raw)
}

pub fn decode(raw: &[u8]) -> Result<Snapshot> {
    ensure!(raw.len() as u64 <= WIRE_LIMIT, "Export exceeds size limit");
    let text = std::str::from_utf8(raw)?;
    let text = text.strip_prefix('\u{feff}').unwrap_or(text);
    let text = trim_ascii(text);
    let json = if text.starts_with('{') {
        text.as_bytes().to_vec()
    } else {
        let hex = export_assignment(text)?;
        ensure!(
            !hex.is_empty()
                && hex.len() % 2 == 0
                && hex
                    .bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
            "Invalid hex export"
        );
        hex.as_bytes()
            .as_chunks::<2>()
            .0
            .iter()
            .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16))
            .collect::<std::result::Result<Vec<_>, _>>()?
    };
    ensure!(
        json.len() as u64 <= MAX_BYTES,
        "Snapshot exceeds size limit"
    );
    let mut de = serde_json::Deserializer::from_slice(&json);
    let value = StrictValue { depth: 0 }.deserialize(&mut de)?;
    de.end()?;
    let snapshot = Snapshot::deserialize(value)?;
    snapshot.validate()?;
    Ok(snapshot)
}

#[cfg(test)]
mod tests {
    use super::*;
    const FIXTURE: &str = r#"{"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{"family":"retail","variant":"live","build":"123","interface":120105},"character":{"name":"Example","realm":"Test"},"sections":{"equipment":{}}}"#;
    #[test]
    fn json_and_saved_variables_agree() {
        let hex: String = FIXTURE.bytes().map(|b| format!("{b:02x}")).collect();
        let lua = format!("\u{feff}\nAzerothOperatorExport = \"{hex}\"\r\n");
        assert_eq!(
            decode(FIXTURE.as_bytes()).unwrap().character.name,
            decode(lua.as_bytes()).unwrap().character.name
        );
        assert!(decode(format!("{lua}; print('injected')").as_bytes()).is_err());
        assert!(decode(b"AzerothOperatorExport = os.execute('bad')").is_err());
        assert!(decode(b"AzerothOperatorExport = \"abc\"").is_err());
        assert!(decode(format!("{lua}\nAzerothOperatorOperations = nil\n").as_bytes()).is_ok());
        assert!(
            decode(format!("{lua}\nAzerothOperatorOperations = nilpotent\n").as_bytes()).is_err()
        );
        assert!(
            decode(
                format!("{lua}\nAzerothOperatorOperations = nil\nAzerothOperatorOperations = nil")
                    .as_bytes()
            )
            .is_err()
        );
        let receipt = format!("{}:applied:create;", "a".repeat(64));
        for combined in [
            format!("{lua}\nAzerothOperatorOperations = \"{receipt}\"\n"),
            format!("AzerothOperatorOperations = \"{receipt}\"\n{lua}"),
        ] {
            // A BOM belongs at the beginning of the file, never between assignments.
            let combined = combined.replace('\u{feff}', "");
            assert_eq!(
                decode(combined.as_bytes()).unwrap().character.name,
                "Example"
            );
        }
        for suffix in [
            "AzerothOperatorOperations = {}".to_string(),
            "AzerothOperatorOperations = os.execute('bad')".to_string(),
            format!("AzerothOperatorOperations = \"{receipt}{receipt}\""),
            format!("AzerothOperatorOperations = \"{receipt}\"\nprint('bad')"),
            "AzerothOperatorOperations = \"unknown\"".to_string(),
            "AzerothOperatorOperations = \"\"\nAzerothOperatorOperations = \"\"".to_string(),
        ] {
            assert!(decode(format!("{lua}{suffix}").as_bytes()).is_err());
        }
    }

    #[test]
    fn import_file_rejects_hardlink_and_preserves_not_found_downcast() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("export.json");
        std::fs::write(&path, FIXTURE).unwrap();
        assert_eq!(import_file(&path).unwrap().character.name, "Example");

        let link = dir.path().join("export_hardlink.json");
        std::fs::hard_link(&path, &link).unwrap();
        assert!(import_file(&path).is_err());
        assert!(import_file(&link).is_err());

        let missing = dir.path().join("missing.lua");
        let err = import_file(&missing).unwrap_err();
        assert!(
            err.downcast_ref::<std::io::Error>()
                .is_some_and(|e| e.kind() == std::io::ErrorKind::NotFound)
        );
    }

    #[test]
    fn strict_saved_variables_parser_rejects_ambiguous_wire_forms() {
        let hex: String = FIXTURE.bytes().map(|b| format!("{b:02x}")).collect();
        let trailing_hex: String = format!("{FIXTURE} {{}}")
            .bytes()
            .map(|b| format!("{b:02x}"))
            .collect();
        assert!(
            decode(format!("\u{feff} \t\nAzerothOperatorExport = \"{hex}\"\r\n").as_bytes())
                .is_ok()
        );
        for bad in [
            format!("AzerothOperatorExport = \"{hex}\"AzerothOperatorOperations = nil"),
            format!("AzerothOperatorOperations = \"\"AzerothOperatorExport = \"{hex}\""),
            format!("\u{feff}\u{feff}AzerothOperatorExport = \"{hex}\""),
            format!("\u{feff}\u{feff}{FIXTURE}"),
            format!("\u{00a0}AzerothOperatorExport = \"{hex}\""),
            format!("AzerothOperatorExport\u{00a0}= \"{hex}\""),
            format!("AzerothOperatorExport =\u{00a0}\"{hex}\""),
            format!("AzerothOperatorExport = \"{hex}\"\u{00a0}AzerothOperatorOperations = nil"),
            format!("AzerothOperatorExport = \"{hex}\"\nAzerothOperatorOperations = nil\u{00a0}"),
            format!("{FIXTURE}\u{00a0}"),
            format!("AzerothOperatorExport = \"{}\"", hex.to_uppercase()),
            format!("AzerothOperatorExport = \"{hex}0\""),
            "AzerothOperatorExport = \"\"".to_string(),
            format!("AzerothOperatorExport = \"{hex}\\\""),
            format!("AzerothOperatorExport = \"{hex}\"\nAzerothOperatorOperations = \"\\\\\""),
            format!("AzerothOperatorExport = \"{hex}\x00\""),
            format!("AzerothOperatorExport = \"{hex}\"\x0c"),
            format!("AzerothOperatorExport = \"{hex}\"\nAzerothOperatorOperations = \"\x01\""),
            format!("{FIXTURE} {{}}"),
            format!("AzerothOperatorExport = \"{trailing_hex}\""),
        ] {
            assert!(decode(bad.as_bytes()).is_err(), "expected error for: {bad:?}");
        }
    }

    #[test]
    fn strict_json_rejects_duplicate_keys_bad_numbers_and_excess_depth() {
        use serde::de::IntoDeserializer;

        // Duplicate keys at top level, nested struct, and arbitrary section map (including escaped).
        for dup in [
            r#"{"schema_version":1,"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{"family":"retail","variant":"live","build":"123","interface":120105},"character":{"name":"Example","realm":"Test"},"sections":{"equipment":{}}}"#,
            r#"{"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{"family":"retail","family":"retail","variant":"live","build":"123","interface":120105},"character":{"name":"Example","realm":"Test"},"sections":{"equipment":{}}}"#,
            r#"{"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{"family":"retail","variant":"live","build":"123","interface":120105},"character":{"name":"Example","realm":"Test"},"sections":{"equipment":{"1":{"item_id":1},"1":{"item_id":2}}}}"#,
            r#"{"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{"family":"retail","variant":"live","build":"123","interface":120105},"character":{"name":"Example","realm":"Test"},"sections":{"equipment":{"1":{"item_id":1},"\u0031":{"item_id":2}}}}"#,
        ] {
            let err = decode(dup.as_bytes()).unwrap_err().to_string();
            assert!(err.contains("Duplicate"), "unexpected error: {err}");
        }

        // Non-finite floats in StrictValue visitor and malformed / non-finite numbers on the wire.
        for non_finite in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let res: std::result::Result<Value, serde::de::value::Error> =
                StrictValue { depth: 0 }.deserialize(non_finite.into_deserializer());
            assert!(res.is_err());
        }
        for bad_num in [
            "NaN",
            "Infinity",
            "-Infinity",
            "1e999",
            "-1e999",
            "01",
            ".5",
            "1.",
            "1e",
            "+1",
        ] {
            let payload = format!(
                r#"{{"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{{"family":"retail","variant":"live","build":"123","interface":120105}},"character":{{"name":"Example","realm":"Test"}},"sections":{{"stats":{{"level":{bad_num}}}}}}}"#
            );
            assert!(
                decode(payload.as_bytes()).is_err(),
                "expected error for number {bad_num}"
            );
        }

        // Exact depth boundary (32 allowed, 33 rejected) for arrays and objects, plus full decode.
        for (open, close) in [("[", "]"), (r#"{"a":"#, "}")] {
            let ok_json = format!(
                "{}0{}",
                open.repeat(MAX_JSON_DEPTH),
                close.repeat(MAX_JSON_DEPTH)
            );
            let mut de = serde_json::Deserializer::from_str(&ok_json);
            assert!(StrictValue { depth: 0 }.deserialize(&mut de).is_ok());

            let deep_json = format!(
                "{}0{}",
                open.repeat(MAX_JSON_DEPTH + 1),
                close.repeat(MAX_JSON_DEPTH + 1)
            );
            let mut de = serde_json::Deserializer::from_str(&deep_json);
            assert!(StrictValue { depth: 0 }.deserialize(&mut de).is_err());
        }
        let deep_section = format!(
            "{}0{}",
            "[".repeat(MAX_JSON_DEPTH),
            "]".repeat(MAX_JSON_DEPTH)
        );
        let deep_snapshot = format!(
            r#"{{"schema_version":1,"source":"fixture","captured_at":"2025-01-01T00:00:00Z","client":{{"family":"retail","variant":"live","build":"123","interface":120105}},"character":{{"name":"Example","realm":"Test"}},"sections":{{"equipment":{deep_section}}}}}"#
        );
        let err = decode(deep_snapshot.as_bytes()).unwrap_err().to_string();
        assert!(err.contains("depth"), "unexpected error: {err}");
    }
}
