# Bot Artifacts JSON Schemas
## Datasette Sierra Suggest Purchase — Evidence, Search Plan, Candidate Sets, and Resolution Report

**Document type:** Data contracts (JSON Schema)  
**Status:** Draft (v1 contracts)  

These schemas define the persisted bot artifacts. They are intended to be:
- stable and versioned,
- validated in tests,
- and safe for analytics pipelines.

Notes:
- All schemas below use JSON Schema Draft 2020-12.
- Each artifact includes a `schema_version` string to allow future migrations.

---

## 1) Evidence Packet Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.local/suggest-purchase/evidence-packet.schema.json",
  "title": "EvidencePacket",
  "type": "object",
  "required": ["schema_version", "created_utc", "inputs", "identifiers", "extracted", "quality"],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^1\\.0(\\.[0-9]+)?$" },
    "created_utc": { "type": "string", "format": "date-time" },
    "inputs": {
      "type": "object",
      "required": ["omni_input"],
      "properties": {
        "omni_input": { "type": "string", "minLength": 1 },
        "narrative_context": { "type": "string" },
        "structured_hints": {
          "type": "object",
          "additionalProperties": true,
          "description": "Optional typed hints from UI (e.g., format_preference, language)."
        }
      },
      "additionalProperties": false
    },
    "identifiers": {
      "type": "object",
      "properties": {
        "isbn": {
          "type": "array",
          "items": { "type": "string" },
          "description": "Canonicalized ISBNs (digits only, ISBN-10/13)"
        },
        "issn": { "type": "array", "items": { "type": "string" } },
        "doi": { "type": "array", "items": { "type": "string" } },
        "wikidata_qid": {
          "type": "array",
          "items": { "type": "string", "pattern": "^Q[1-9][0-9]*$" }
        },
        "urls": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["url"],
            "properties": {
              "url": { "type": "string", "format": "uri" },
              "normalized_url": { "type": "string", "format": "uri" },
              "domain": { "type": "string" },
              "classified_as": {
                "type": "string",
                "enum": ["publisher", "retailer", "discovery", "library_catalog", "unknown"]
              },
              "extracted_ids": {
                "type": "object",
                "additionalProperties": true,
                "description": "IDs extracted from the URL (e.g., isbn, asin, google_books_id)."
              }
            },
            "additionalProperties": false
          }
        }
      },
      "additionalProperties": false
    },
    "extracted": {
      "type": "object",
      "properties": {
        "title_guess": { "type": "string" },
        "author_guess": { "type": "string" },
        "series_guess": { "type": "string" },
        "volume_guess": { "type": "string" },
        "publisher_guess": { "type": "string" },
        "year_guess": { "type": "integer", "minimum": 1000, "maximum": 3000 },
        "edition_guess": { "type": "string" },
        "format_hints": { "type": "array", "items": { "type": "string" } },
        "language_hints": { "type": "array", "items": { "type": "string" } },
        "llm_extraction": {
          "type": "object",
          "additionalProperties": true,
          "description": "Optional: structured extraction output if an LLM is used."
        }
      },
      "additionalProperties": false
    },
    "quality": {
      "type": "object",
      "required": ["signals"],
      "properties": {
        "signals": {
          "type": "object",
          "properties": {
            "valid_isbn_present": { "type": "boolean" },
            "valid_issn_present": { "type": "boolean" },
            "doi_present": { "type": "boolean" },
            "url_present": { "type": "boolean" },
            "title_like_text_present": { "type": "boolean" },
            "author_like_text_present": { "type": "boolean" }
          },
          "additionalProperties": false
        },
        "warnings": { "type": "array", "items": { "type": "string" } },
        "errors": { "type": "array", "items": { "type": "string" } }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

---

## 2) Search Plan Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.local/suggest-purchase/search-plan.schema.json",
  "title": "SearchPlan",
  "type": "object",
  "required": ["schema_version", "created_utc", "targets"],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^1\\.0(\\.[0-9]+)?$" },
    "created_utc": { "type": "string", "format": "date-time" },
    "targets": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["target_name", "queries"],
        "properties": {
          "target_name": {
            "type": "string",
            "description": "e.g., sierra_keyword_search, consortium_discovery, authority_openlibrary"
          },
          "queries": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["tier", "query_string", "rationale"],
              "properties": {
                "tier": { "type": "integer", "minimum": 1, "maximum": 4 },
                "query_string": { "type": "string", "minLength": 1 },
                "rationale": { "type": "string", "minLength": 1 },
                "expected_precision": {
                  "type": "string",
                  "enum": ["high", "medium", "low"]
                },
                "filters": {
                  "type": "object",
                  "additionalProperties": true,
                  "description": "Optional target-specific filters (format, language, etc.)"
                }
              },
              "additionalProperties": false
            }
          }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

---

## 3) Candidate Sets Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.local/suggest-purchase/candidate-sets.schema.json",
  "title": "CandidateSets",
  "type": "object",
  "required": ["schema_version", "created_utc", "sources"],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^1\\.0(\\.[0-9]+)?$" },
    "created_utc": { "type": "string", "format": "date-time" },
    "sources": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["source_name", "results"],
        "properties": {
          "source_name": { "type": "string" },
          "results": {
            "type": "array",
            "items": {
              "type": "object",
              "required": ["query_string", "candidates"],
              "properties": {
                "query_string": { "type": "string" },
                "error": { "type": "string" },
                "candidates": {
                  "type": "array",
                  "items": {
                    "type": "object",
                    "required": ["candidate_id", "title"],
                    "properties": {
                      "candidate_id": { "type": "string" },
                      "title": { "type": "string" },
                      "subtitle": { "type": "string" },
                      "authors": { "type": "array", "items": { "type": "string" } },
                      "publisher": { "type": "string" },
                      "publication_year": { "type": "integer" },
                      "language": { "type": "string" },
                      "format": { "type": "string" },
                      "identifiers": {
                        "type": "object",
                        "additionalProperties": true,
                        "description": "e.g., {isbn: [...], issn: [...], doi: [...]}"
                      },
                      "source_rank": { "type": "integer", "minimum": 1 },
                      "source_score": { "type": "number" },
                      "source_record_ref": {
                        "type": "object",
                        "additionalProperties": true,
                        "description": "Optional: source-specific record references (bib id, url, etc.)"
                      }
                    },
                    "additionalProperties": false
                  }
                }
              },
              "additionalProperties": false
            }
          }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

---

## 4) Resolution Report Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.local/suggest-purchase/resolution-report.schema.json",
  "title": "ResolutionReport",
  "type": "object",
  "required": ["schema_version", "created_utc", "decision", "top_candidates"],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^1\\.0(\\.[0-9]+)?$" },
    "created_utc": { "type": "string", "format": "date-time" },
    "decision": {
      "type": "object",
      "required": ["category"],
      "properties": {
        "category": {
          "type": "string",
          "enum": ["auto_resolved", "needs_patron_confirmation", "needs_staff_review"]
        },
        "selected_candidate_id": { "type": "string" },
        "confidence": { "type": "number", "minimum": 0, "maximum": 1 },
        "margin_over_second": { "type": "number", "minimum": 0, "maximum": 1 },
        "summary": { "type": "string" }
      },
      "additionalProperties": false
    },
    "top_candidates": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["candidate_id", "probability", "features"],
        "properties": {
          "candidate_id": { "type": "string" },
          "probability": { "type": "number", "minimum": 0, "maximum": 1 },
          "display": {
            "type": "object",
            "properties": {
              "title": { "type": "string" },
              "authors": { "type": "array", "items": { "type": "string" } },
              "publication_year": { "type": "integer" },
              "format": { "type": "string" },
              "language": { "type": "string" }
            },
            "additionalProperties": false
          },
          "features": {
            "type": "object",
            "description": "Feature values used by the scoring model.",
            "additionalProperties": {
              "anyOf": [
                { "type": "number" },
                { "type": "boolean" },
                { "type": "string" },
                { "type": "null" }
              ]
            }
          },
          "feature_contributions": {
            "type": "object",
            "description": "Optional: contribution of each feature to the total score (for explainability).",
            "additionalProperties": { "type": "number" }
          }
        },
        "additionalProperties": false
      }
    },
    "warnings": { "type": "array", "items": { "type": "string" } },
    "errors": { "type": "array", "items": { "type": "string" } }
  },
  "additionalProperties": false
}
```

---

## 5) Versioning guidance

- Increment patch `1.0.x` for backwards-compatible additions (new optional fields).
- Increment minor `1.y` for structural changes that require migration logic.
- Persist `schema_version` with each artifact and validate on read.

---

## 6) Recommended testing approach for contracts

- Unit tests validate that artifact producers emit objects that validate against these schemas.
- Integration tests validate that the full pipeline produces:
  - evidence packet,
  - search plan,
  - candidate sets (possibly empty),
  - resolution report (always present),
  even if some sources fail.
