// GENERATED — do not edit by hand.
//
// The JSON schema of every distinct config-area model, exactly as
// GET /api/config/schema/{area} serves it. Regenerate after changing an area
// model in backend/src/boerdi/domain/config_models/:
//
//   cd backend && uv run python scripts/export_area_schemas.py
//
// The point of testing against these instead of hand-written samples: the
// mapper must cope with what pydantic really emits, not with what we imagine
// it emits.
//
// AREA_SCHEMAS holds one key per distinct MODEL, so areas sharing a model
// (the four LayerDoc areas) appear once. AREA_KEYS holds ALL of them — it is
// what a view's configured area key is checked against.
import type { JsonSchema } from './json-schema';

export const AREA_SCHEMAS: Readonly<Record<string, JsonSchema>> =
{
  "06-ablaeufe": {
    "$defs": {
      "AblaufTest": {
        "additionalProperties": true,
        "description": "AS-1 (Plan 2026-11-09 §5c): ein Testfall, mit dem echten Treiber simuliert — ohne LLM, MCP,\nAuftrag oder Freigabe (``services/ablauf/simulation``).",
        "properties": {
          "name": {
            "maxLength": 80,
            "minLength": 1,
            "title": "Name",
            "type": "string"
          },
          "teile": {
            "additionalProperties": true,
            "default": {},
            "title": "Teile",
            "type": "object"
          },
          "werkzeuge": {
            "additionalProperties": true,
            "default": {},
            "title": "Werkzeuge",
            "type": "object"
          },
          "eingaben": {
            "default": [],
            "items": {
              "$ref": "#/$defs/TestEingabe"
            },
            "maxItems": 30,
            "title": "Eingaben",
            "type": "array"
          },
          "erwartet": {
            "$ref": "#/$defs/TestErwartung",
            "default": {
              "weg": [],
              "status": null,
              "ende": null,
              "teile": []
            }
          },
          "start": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Start"
          },
          "quelle": {
            "default": "gastseite",
            "pattern": "^(gastseite|ki)$",
            "title": "Quelle",
            "type": "string",
            "x-choices": [
              "gastseite",
              "ki"
            ]
          },
          "angemeldet": {
            "default": true,
            "title": "Angemeldet",
            "type": "boolean"
          },
          "ab": {
            "anyOf": [
              {
                "pattern": "^[a-z][a-z0-9_]{0,39}$",
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ab",
            "x-widget": "schritt-ziel"
          },
          "gewaehlt": {
            "default": [],
            "items": {
              "maxLength": 40,
              "type": "string"
            },
            "maxItems": 20,
            "title": "Gewaehlt",
            "type": "array"
          },
          "seite": {
            "default": "/",
            "maxLength": 500,
            "title": "Seite",
            "type": "string"
          }
        },
        "required": [
          "name"
        ],
        "title": "AblaufTest",
        "type": "object"
      },
      "AgentSchritt": {
        "additionalProperties": true,
        "description": "Paket A2b: was die KI in einem ``agent``-Schritt darf — Grenzen prüft ``pruefung``.",
        "properties": {
          "werkzeuge": {
            "default": [],
            "items": {
              "type": "string",
              "x-catalog": "agent_werkzeuge",
              "x-catalog-fest": true
            },
            "title": "Werkzeuge",
            "type": "array"
          },
          "hinweis": {
            "anyOf": [
              {
                "additionalProperties": {
                  "type": "string",
                  "x-widget": "textarea"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Hinweis",
            "x-sprachen": true
          },
          "ausgabe": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "vorgang_teile"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ausgabe"
          },
          "zuege": {
            "default": 5,
            "title": "Zuege",
            "type": "integer"
          },
          "vorgaben": {
            "anyOf": [
              {
                "additionalProperties": {
                  "maxLength": 2000,
                  "type": "string",
                  "x-widget": "textarea"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Vorgaben",
            "x-sprachen": true
          },
          "startknopf": {
            "anyOf": [
              {
                "additionalProperties": {
                  "maxLength": 60,
                  "type": "string"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Startknopf",
            "x-sprachen": true
          },
          "vorbelegen": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Vorbelegen"
          },
          "feste_argumente": {
            "anyOf": [
              {
                "additionalProperties": {
                  "additionalProperties": true,
                  "type": "object"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Feste Argumente"
          }
        },
        "title": "AgentSchritt",
        "type": "object"
      },
      "Aufteilen": {
        "additionalProperties": true,
        "description": "Paket R1 (Plan 2026-11-12, R-E13, N14): eine lange Liste im Argument ``argument`` geht in\nTeilaufträgen zu je höchstens ``hoechstens`` Einträgen an die B-API — nacheinander, je\n„Stand prüfen“ der nächste. Mehr als ``auftrag_teile.MAX_TEILE`` Teile werden nie gestartet;\ndie Teile werden dann größer (nichts fällt weg).",
        "properties": {
          "argument": {
            "pattern": "^[A-Za-z_][A-Za-z0-9_]{0,63}$",
            "title": "Argument",
            "type": "string"
          },
          "hoechstens": {
            "maximum": 200,
            "minimum": 1,
            "title": "Hoechstens",
            "type": "integer"
          }
        },
        "required": [
          "argument",
          "hoechstens"
        ],
        "title": "Aufteilen",
        "type": "object"
      },
      "Ausloeser": {
        "additionalProperties": true,
        "properties": {
          "art": {
            "pattern": "^(knopf|agent|text|modul|extern|seite)$",
            "title": "Art",
            "type": "string",
            "x-choices": [
              "knopf",
              "agent",
              "text",
              "modul",
              "extern",
              "seite"
            ]
          },
          "modus": {
            "default": "vorschlagen",
            "title": "Modus",
            "type": "string",
            "x-choices": [
              "vorschlagen",
              "direkt"
            ]
          },
          "wendungen": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Wendungen",
            "type": "array"
          },
          "modul": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "ablauf_module",
                "x-catalog-fest": true
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Modul"
          },
          "wenn_teil": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "vorgang_teile"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Wenn Teil"
          },
          "muster": {
            "default": [],
            "items": {
              "maxLength": 200,
              "type": "string"
            },
            "title": "Muster",
            "type": "array"
          }
        },
        "required": [
          "art"
        ],
        "title": "Ausloeser",
        "type": "object"
      },
      "Freitext": {
        "additionalProperties": true,
        "description": "AS-3a: getippter Text an einem Schritt mit Schnellantworten wird der Teil ``schreibt``,\ndann geht es zum Schritt ``ziel``.",
        "properties": {
          "ziel": {
            "pattern": "^[a-z][a-z0-9_]{0,39}$",
            "title": "Ziel",
            "type": "string",
            "x-widget": "schritt-ziel"
          },
          "schreibt": {
            "maxLength": 40,
            "title": "Schreibt",
            "type": "string",
            "x-catalog": "vorgang_teile"
          }
        },
        "required": [
          "ziel",
          "schreibt"
        ],
        "title": "Freitext",
        "type": "object"
      },
      "Schnellantwort": {
        "additionalProperties": true,
        "description": "AS-3a (Plan 2026-11-09, D2): eine Schnellantwort — ein Chip mit Label je Sprache; die Wahl\nführt zum Schritt ``ziel``.",
        "properties": {
          "id": {
            "pattern": "^[a-z][a-z0-9_]{0,39}$",
            "title": "Id",
            "type": "string"
          },
          "label": {
            "additionalProperties": {
              "maxLength": 60,
              "type": "string"
            },
            "title": "Label",
            "type": "object",
            "x-sprachen": true
          },
          "ziel": {
            "pattern": "^[a-z][a-z0-9_]{0,39}$",
            "title": "Ziel",
            "type": "string",
            "x-widget": "schritt-ziel"
          },
          "synonyme": {
            "anyOf": [
              {
                "items": {
                  "maxLength": 60,
                  "minLength": 3,
                  "type": "string"
                },
                "maxItems": 30,
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Synonyme"
          },
          "verwirft": {
            "anyOf": [
              {
                "items": {
                  "pattern": "^[a-z][a-z0-9_]{0,39}$",
                  "type": "string",
                  "x-catalog": "vorgang_teile"
                },
                "maxItems": 10,
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Verwirft"
          }
        },
        "required": [
          "id",
          "label",
          "ziel"
        ],
        "title": "Schnellantwort",
        "type": "object"
      },
      "Schritt": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "pattern": "^[a-z][a-z0-9_]{0,39}$",
            "title": "Id",
            "type": "string"
          },
          "typ": {
            "pattern": "^(nachricht|modul|werkzeug|verzweigung|agent|auftrag|seite|ende)$",
            "title": "Typ",
            "type": "string",
            "x-choices": [
              "nachricht",
              "modul",
              "werkzeug",
              "verzweigung",
              "agent",
              "auftrag",
              "seite",
              "ende"
            ]
          },
          "text": {
            "anyOf": [
              {
                "additionalProperties": {
                  "type": "string",
                  "x-widget": "textarea"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Text",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "agent",
                "auftrag",
                "ende",
                "modul",
                "nachricht",
                "seite"
              ]
            },
            "x-sprachen": true
          },
          "modul": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "ablauf_module",
                "x-catalog-fest": true
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Modul",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "modul"
              ]
            }
          },
          "daten": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object",
                "x-widget": "teil-werte"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Daten",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "modul"
              ]
            }
          },
          "werkzeug": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "ablauf_werkzeuge",
                "x-catalog-fest": true
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Werkzeug",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "werkzeug"
              ]
            }
          },
          "flow": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "ablauf_flows",
                "x-catalog-fest": true
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Flow",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag"
              ]
            }
          },
          "argumente": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object",
                "x-widget": "teil-werte"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Argumente",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag",
                "werkzeug"
              ]
            }
          },
          "warten": {
            "anyOf": [
              {
                "pattern": "^(frei|gesperrt)$",
                "type": "string",
                "x-choices": [
                  "frei",
                  "gesperrt"
                ]
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Warten",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag"
              ]
            }
          },
          "repo_schreibt": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Repo Schreibt",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag"
              ]
            }
          },
          "zustimmung": {
            "anyOf": [
              {
                "pattern": "^(freigabe|upload)$",
                "type": "string",
                "x-choices": [
                  "freigabe",
                  "upload"
                ]
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Zustimmung",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag"
              ]
            }
          },
          "ausstieg": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ausstieg",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "ende"
              ]
            }
          },
          "schreibt": {
            "anyOf": [
              {
                "type": "string",
                "x-catalog": "vorgang_teile"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Schreibt",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag",
                "nachricht",
                "werkzeug"
              ]
            }
          },
          "freigabe": {
            "anyOf": [
              {
                "additionalProperties": {
                  "type": "string"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Freigabe",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "werkzeug"
              ]
            },
            "x-sprachen": true
          },
          "dateien_holen": {
            "anyOf": [
              {
                "items": {
                  "pattern": "^[A-Za-z0-9_-]{1,64}$",
                  "type": "string"
                },
                "maxItems": 3,
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Dateien Holen",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag"
              ]
            }
          },
          "aufteilen": {
            "anyOf": [
              {
                "$ref": "#/$defs/Aufteilen"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "auftrag"
              ]
            }
          },
          "weiter": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "items": {
                  "$ref": "#/$defs/Weiter"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Weiter",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "agent",
                "auftrag",
                "modul",
                "nachricht",
                "seite",
                "verzweigung",
                "werkzeug"
              ]
            },
            "x-widget": "weiter"
          },
          "bei_fehler": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Bei Fehler",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "agent",
                "auftrag",
                "modul",
                "werkzeug"
              ]
            },
            "x-widget": "schritt-ziel"
          },
          "optionen": {
            "anyOf": [
              {
                "items": {
                  "$ref": "#/$defs/Schnellantwort"
                },
                "maxItems": 50,
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Optionen",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "modul",
                "nachricht"
              ]
            }
          },
          "freitext": {
            "anyOf": [
              {
                "$ref": "#/$defs/Freitext"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "modul",
                "nachricht"
              ]
            }
          },
          "text_antworten": {
            "anyOf": [
              {
                "items": {
                  "$ref": "#/$defs/TextAntwort"
                },
                "maxItems": 3,
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Text Antworten",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "nachricht"
              ]
            }
          },
          "synonyme_im_satz": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Synonyme Im Satz",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "nachricht"
              ]
            }
          },
          "kein_treffer": {
            "anyOf": [
              {
                "additionalProperties": {
                  "maxLength": 600,
                  "type": "string",
                  "x-widget": "textarea"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Kein Treffer",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "nachricht"
              ]
            },
            "x-sprachen": true
          },
          "agent": {
            "anyOf": [
              {
                "$ref": "#/$defs/AgentSchritt"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "agent"
              ]
            }
          },
          "url": {
            "anyOf": [
              {
                "maxLength": 500,
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Url",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "seite"
              ]
            }
          },
          "label": {
            "anyOf": [
              {
                "additionalProperties": {
                  "maxLength": 60,
                  "type": "string"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Label",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "seite"
              ]
            },
            "x-sprachen": true
          },
          "ankunft": {
            "anyOf": [
              {
                "items": {
                  "maxLength": 200,
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ankunft",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "seite"
              ]
            }
          },
          "abweichung": {
            "anyOf": [
              {
                "additionalProperties": {
                  "maxLength": 600,
                  "type": "string",
                  "x-widget": "textarea"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Abweichung",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "seite"
              ]
            },
            "x-sprachen": true
          },
          "umsehen": {
            "anyOf": [
              {
                "$ref": "#/$defs/Umsehen"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "seite"
              ]
            }
          },
          "text_erneut": {
            "anyOf": [
              {
                "additionalProperties": {
                  "type": "string",
                  "x-widget": "textarea"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Text Erneut",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "seite"
              ]
            },
            "x-sprachen": true
          }
        },
        "required": [
          "id",
          "typ"
        ],
        "title": "Schritt",
        "type": "object"
      },
      "StartFeld": {
        "additionalProperties": true,
        "description": "AS-4a (Plan 2026-11-09 §5f, E2 A): ein Feld der Startdaten. Die Daten prüft\n``services/ablauf/startdaten`` — sie sind Eingaben, nie Rechte.",
        "properties": {
          "name": {
            "pattern": "^[a-z][a-z0-9_]{1,29}$",
            "title": "Name",
            "type": "string"
          },
          "typ": {
            "pattern": "^(text|nodeid|zahl|ja_nein)$",
            "title": "Typ",
            "type": "string",
            "x-choices": [
              "text",
              "nodeid",
              "zahl",
              "ja_nein"
            ]
          },
          "pflicht": {
            "default": false,
            "title": "Pflicht",
            "type": "boolean"
          },
          "beschreibung": {
            "additionalProperties": {
              "maxLength": 200,
              "type": "string"
            },
            "default": {},
            "title": "Beschreibung",
            "type": "object",
            "x-sprachen": true
          },
          "max_zeichen": {
            "default": 200,
            "maximum": 500,
            "minimum": 1,
            "title": "Max Zeichen",
            "type": "integer",
            "x-nur-bei": {
              "feld": "typ",
              "werte": [
                "text"
              ]
            }
          }
        },
        "required": [
          "name",
          "typ"
        ],
        "title": "StartFeld",
        "type": "object"
      },
      "TestEingabe": {
        "additionalProperties": true,
        "description": "AS-1: was ein Testfall an einem wartenden Schritt eingibt — je nach Wartepunkt eines\ndavon.",
        "properties": {
          "bei": {
            "pattern": "^[a-z][a-z0-9_]{0,39}$",
            "title": "Bei",
            "type": "string",
            "x-widget": "schritt-ziel"
          },
          "antwort": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Antwort"
          },
          "ergebnis": {
            "anyOf": [
              {
                "additionalProperties": true,
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ergebnis"
          },
          "fehler": {
            "default": false,
            "title": "Fehler",
            "type": "boolean"
          },
          "freigabe": {
            "anyOf": [
              {
                "enum": [
                  "ja",
                  "nein"
                ],
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Freigabe"
          },
          "teile": {
            "additionalProperties": true,
            "default": {},
            "title": "Teile",
            "type": "object"
          },
          "option": {
            "anyOf": [
              {
                "maxLength": 40,
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Option"
          },
          "text": {
            "anyOf": [
              {
                "maxLength": 2000,
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Text"
          },
          "seite": {
            "anyOf": [
              {
                "maxLength": 500,
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Seite"
          }
        },
        "required": [
          "bei"
        ],
        "title": "TestEingabe",
        "type": "object"
      },
      "TestErwartung": {
        "additionalProperties": true,
        "description": "AS-1: was nach den Eingaben gelten soll — nur, was gesetzt ist, wird verglichen.",
        "properties": {
          "weg": {
            "default": [],
            "items": {
              "maxLength": 40,
              "type": "string"
            },
            "maxItems": 200,
            "title": "Weg",
            "type": "array"
          },
          "status": {
            "anyOf": [
              {
                "enum": [
                  "fertig",
                  "fehler",
                  "wartet_person",
                  "wartet_ki",
                  "wartet_auftrag",
                  "wartet_freigabe",
                  "wartet_wahl",
                  "wartet_seite",
                  "nicht_gestartet"
                ],
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Status"
          },
          "ende": {
            "anyOf": [
              {
                "maxLength": 40,
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ende"
          },
          "teile": {
            "default": [],
            "items": {
              "maxLength": 40,
              "type": "string"
            },
            "maxItems": 20,
            "title": "Teile",
            "type": "array"
          }
        },
        "title": "TestErwartung",
        "type": "object"
      },
      "TextAntwort": {
        "additionalProperties": true,
        "description": "Plan 2026-11-20, G2a: ein Chip, der wie getippter Text zählt — keine Wahl. Der Schritt\nnimmt ihn wie jeden Text: trifft er keine Option, kommt ``kein_treffer``, danach endet ein\nAblauf mit ``endet_bei_text`` (in der Tour ist „Bin mir nicht sicher“ ein Fehlversuch).",
        "properties": {
          "label": {
            "additionalProperties": {
              "maxLength": 60,
              "type": "string"
            },
            "title": "Label",
            "type": "object",
            "x-sprachen": true
          }
        },
        "required": [
          "label"
        ],
        "title": "TextAntwort",
        "type": "object"
      },
      "Umsehen": {
        "additionalProperties": true,
        "description": "WF-4 (Plan 2026-11-15): Auf diesen Seiten sieht sich die Person um, während ein ``seite``-\nSchritt wartet (die Angebote der Webseitenführung) — statt des Hinweises ``abweichung`` dieser\nText, mit demselben Chip.",
        "properties": {
          "muster": {
            "items": {
              "maxLength": 200,
              "type": "string"
            },
            "title": "Muster",
            "type": "array"
          },
          "text": {
            "additionalProperties": {
              "maxLength": 600,
              "type": "string",
              "x-widget": "textarea"
            },
            "title": "Text",
            "type": "object",
            "x-sprachen": true
          }
        },
        "required": [
          "muster",
          "text"
        ],
        "title": "Umsehen",
        "type": "object"
      },
      "Weiter": {
        "additionalProperties": true,
        "description": "Eine Regel der Verzweigung — die erste passende gilt; ``sonst`` zuletzt.",
        "properties": {
          "wenn_teil": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Wenn Teil"
          },
          "wenn_gewaehlt": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Wenn Gewaehlt"
          },
          "wenn_wert": {
            "anyOf": [
              {
                "$ref": "#/$defs/WennWert"
              },
              {
                "type": "null"
              }
            ],
            "default": null
          },
          "wenn_seite": {
            "anyOf": [
              {
                "items": {
                  "maxLength": 200,
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Wenn Seite"
          },
          "dann": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Dann"
          },
          "sonst": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Sonst"
          }
        },
        "title": "Weiter",
        "type": "object"
      },
      "WennWert": {
        "additionalProperties": true,
        "description": "AS-3c (Plan 2026-11-09, D4): eine Stelle eines Teils mit einem Wert vergleichen\n(``services/ablauf/vergleich``).",
        "properties": {
          "quelle": {
            "maxLength": 200,
            "title": "Quelle",
            "type": "string"
          },
          "vergleich": {
            "pattern": "^(gleich|enthaelt|vorhanden|leer|groesser|kleiner)$",
            "title": "Vergleich",
            "type": "string",
            "x-choices": [
              "gleich",
              "enthaelt",
              "vorhanden",
              "leer",
              "groesser",
              "kleiner"
            ]
          },
          "wert": {
            "anyOf": [
              {
                "maxLength": 200,
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Wert"
          }
        },
        "required": [
          "quelle",
          "vergleich"
        ],
        "title": "WennWert",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "id": {
        "pattern": "^[a-z][a-z0-9_]{0,39}$",
        "title": "Id",
        "type": "string"
      },
      "titel": {
        "additionalProperties": {
          "maxLength": 120,
          "type": "string"
        },
        "title": "Titel",
        "type": "object",
        "x-sprachen": true
      },
      "beschreibung": {
        "default": "",
        "maxLength": 600,
        "title": "Beschreibung",
        "type": "string",
        "x-widget": "textarea"
      },
      "wann": {
        "default": [],
        "items": {
          "maxLength": 200,
          "type": "string"
        },
        "maxItems": 5,
        "title": "Wann",
        "type": "array"
      },
      "nicht_wann": {
        "default": [],
        "items": {
          "maxLength": 200,
          "type": "string"
        },
        "maxItems": 5,
        "title": "Nicht Wann",
        "type": "array"
      },
      "aktiv": {
        "default": false,
        "title": "Aktiv",
        "type": "boolean"
      },
      "endet_bei_text": {
        "anyOf": [
          {
            "type": "boolean"
          },
          {
            "type": "null"
          }
        ],
        "default": null,
        "title": "Endet Bei Text"
      },
      "tour_chip": {
        "anyOf": [
          {
            "type": "boolean"
          },
          {
            "type": "null"
          }
        ],
        "default": null,
        "title": "Tour Chip"
      },
      "ausloeser": {
        "default": [],
        "items": {
          "$ref": "#/$defs/Ausloeser"
        },
        "title": "Ausloeser",
        "type": "array"
      },
      "voraussetzungen": {
        "default": [],
        "items": {
          "type": "string",
          "x-choices": [
            "anmeldung",
            "dokument_lesen"
          ]
        },
        "title": "Voraussetzungen",
        "type": "array"
      },
      "start": {
        "anyOf": [
          {
            "items": {
              "$ref": "#/$defs/StartFeld"
            },
            "maxItems": 10,
            "type": "array"
          },
          {
            "type": "null"
          }
        ],
        "default": null,
        "title": "Start"
      },
      "schritte": {
        "default": [],
        "items": {
          "$ref": "#/$defs/Schritt"
        },
        "title": "Schritte",
        "type": "array"
      },
      "tests": {
        "default": [],
        "items": {
          "$ref": "#/$defs/AblaufTest"
        },
        "maxItems": 20,
        "title": "Tests",
        "type": "array"
      }
    },
    "required": [
      "id",
      "titel"
    ],
    "title": "AblaufArea",
    "type": "object",
    "x-widget": "ablauf"
  },
  "05-canvas/material-types": {
    "$defs": {
      "MaterialType": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "label_en": {
            "default": "",
            "title": "Label En",
            "type": "string"
          },
          "emoji": {
            "default": "",
            "title": "Emoji",
            "type": "string"
          },
          "category": {
            "default": "",
            "title": "Category",
            "type": "string"
          },
          "structure": {
            "default": "",
            "title": "Structure",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "required": [
          "id"
        ],
        "title": "MaterialType",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "agent_werkzeug": {
        "default": true,
        "title": "Agent Werkzeug",
        "type": "boolean"
      },
      "global_rules": {
        "default": "",
        "title": "Global Rules",
        "type": "string",
        "x-widget": "textarea"
      },
      "material_types": {
        "default": [],
        "items": {
          "$ref": "#/$defs/MaterialType"
        },
        "title": "Material Types",
        "type": "array"
      }
    },
    "title": "CanvasMaterialTypesArea",
    "type": "object"
  },
  "05-canvas/persona-priorities": {
    "additionalProperties": true,
    "properties": {
      "analytical_personas": {
        "default": [],
        "items": {
          "type": "string"
        },
        "title": "Analytical Personas",
        "type": "array"
      }
    },
    "title": "CanvasPersonaPrioritiesArea",
    "type": "object"
  },
  "05-canvas/type-aliases": {
    "additionalProperties": true,
    "properties": {
      "aliases": {
        "additionalProperties": {
          "type": "string"
        },
        "default": {},
        "title": "Aliases",
        "type": "object"
      },
      "short_whitelist": {
        "default": [],
        "items": {
          "type": "string"
        },
        "title": "Short Whitelist",
        "type": "array"
      },
      "lrt_to_type": {
        "additionalProperties": {
          "type": "string"
        },
        "default": {},
        "title": "Lrt To Type",
        "type": "object"
      }
    },
    "title": "CanvasTypeAliasesArea",
    "type": "object"
  },
  "01-base/card-pipeline": {
    "$defs": {
      "CardPipelineBlock": {
        "additionalProperties": true,
        "properties": {
          "pool_size": {
            "default": 20,
            "title": "Pool Size",
            "type": "integer"
          },
          "llm_curation_pool": {
            "default": 15,
            "title": "Llm Curation Pool",
            "type": "integer"
          },
          "final_selection_size": {
            "default": 5,
            "title": "Final Selection Size",
            "type": "integer"
          },
          "enable_llm_curation": {
            "default": true,
            "title": "Enable Llm Curation",
            "type": "boolean"
          },
          "min_displayed_cards": {
            "default": 5,
            "title": "Min Displayed Cards",
            "type": "integer"
          },
          "known_repo_hosts": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Known Repo Hosts",
            "type": "array"
          },
          "repo_base_url": {
            "default": "",
            "title": "Repo Base Url",
            "type": "string"
          }
        },
        "title": "CardPipelineBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "card_pipeline": {
        "$ref": "#/$defs/CardPipelineBlock",
        "default": {
          "pool_size": 20,
          "llm_curation_pool": 15,
          "final_selection_size": 5,
          "enable_llm_curation": true,
          "min_displayed_cards": 5,
          "known_repo_hosts": [],
          "repo_base_url": ""
        }
      }
    },
    "title": "CardPipelineArea",
    "type": "object"
  },
  "01-base/classify-overrides": {
    "$defs": {
      "CurationReroute": {
        "additionalProperties": true,
        "description": "Netz unter dem Klassifikator für Kurations-Aufträge (Paket 10, S-7) —\ndie Regel steht in ``domain/kuration_umleitung``.",
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "verbs": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Verbs",
            "type": "array"
          },
          "objects": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Objects",
            "type": "array"
          },
          "question_words": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Question Words",
            "type": "array"
          }
        },
        "title": "CurationReroute",
        "type": "object"
      },
      "FewShotExample": {
        "additionalProperties": true,
        "properties": {
          "input": {
            "title": "Input",
            "type": "string"
          },
          "intent": {
            "default": "",
            "title": "Intent",
            "type": "string",
            "x-catalog": "intents"
          },
          "pattern": {
            "default": "",
            "title": "Pattern",
            "type": "string",
            "x-catalog": "patterns"
          },
          "note": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Note"
          }
        },
        "required": [
          "input"
        ],
        "title": "FewShotExample",
        "type": "object"
      },
      "IntentOverride": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "intent": {
            "default": "",
            "title": "Intent",
            "type": "string",
            "x-catalog": "intents"
          },
          "triggers": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Triggers",
            "type": "array"
          }
        },
        "required": [
          "id"
        ],
        "title": "IntentOverride",
        "type": "object"
      },
      "PersonaOverride": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "persona": {
            "default": "",
            "title": "Persona",
            "type": "string",
            "x-catalog": "personas"
          },
          "triggers": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Triggers",
            "type": "array"
          },
          "except_explicit_role": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Except Explicit Role",
            "type": "array"
          },
          "requires_all": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Requires All",
            "type": "array"
          },
          "requires_any": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Requires Any",
            "type": "array"
          }
        },
        "required": [
          "id"
        ],
        "title": "PersonaOverride",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "persona_overrides": {
        "default": [],
        "items": {
          "$ref": "#/$defs/PersonaOverride"
        },
        "title": "Persona Overrides",
        "type": "array"
      },
      "intent_overrides": {
        "default": [],
        "items": {
          "$ref": "#/$defs/IntentOverride"
        },
        "title": "Intent Overrides",
        "type": "array"
      },
      "intent_conflict_rule": {
        "default": "",
        "title": "Intent Conflict Rule",
        "type": "string",
        "x-widget": "textarea"
      },
      "topic_overrides": {
        "additionalProperties": true,
        "default": {},
        "title": "Topic Overrides",
        "type": "object"
      },
      "pattern_disambiguators_legacy": {
        "default": [],
        "items": {
          "additionalProperties": true,
          "type": "object"
        },
        "title": "Pattern Disambiguators Legacy",
        "type": "array"
      },
      "few_shot_examples": {
        "default": [],
        "items": {
          "$ref": "#/$defs/FewShotExample"
        },
        "title": "Few Shot Examples",
        "type": "array"
      },
      "curation_reroute": {
        "$ref": "#/$defs/CurationReroute",
        "default": {
          "enabled": true,
          "verbs": [],
          "objects": [],
          "question_words": []
        }
      }
    },
    "title": "ClassifyOverridesArea",
    "type": "object"
  },
  "01-base/context-actions": {
    "$defs": {
      "ContextActionsBlock": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "report_url": {
            "default": "",
            "title": "Report Url",
            "type": "string"
          },
          "own_hosts": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Own Hosts",
            "type": "array"
          },
          "greetings": {
            "additionalProperties": {
              "type": "string",
              "x-widget": "textarea"
            },
            "default": {},
            "title": "Greetings",
            "type": "object"
          },
          "greetings_en": {
            "additionalProperties": {
              "type": "string",
              "x-widget": "textarea"
            },
            "default": {},
            "title": "Greetings En",
            "type": "object"
          },
          "pills": {
            "additionalProperties": {
              "items": {
                "$ref": "#/$defs/ContextPill"
              },
              "type": "array"
            },
            "default": {},
            "title": "Pills",
            "type": "object"
          },
          "duplicate_greeting": {
            "default": "",
            "title": "Duplicate Greeting",
            "type": "string"
          },
          "duplicate_greeting_en": {
            "default": "",
            "title": "Duplicate Greeting En",
            "type": "string"
          },
          "duplicate_pill_label": {
            "default": "",
            "title": "Duplicate Pill Label",
            "type": "string"
          },
          "duplicate_pill_label_en": {
            "default": "",
            "title": "Duplicate Pill Label En",
            "type": "string"
          },
          "curate_prompt": {
            "default": "",
            "title": "Curate Prompt",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "ContextActionsBlock",
        "type": "object"
      },
      "ContextPill": {
        "additionalProperties": true,
        "properties": {
          "label": {
            "title": "Label",
            "type": "string"
          },
          "label_en": {
            "default": "",
            "title": "Label En",
            "type": "string"
          },
          "kind": {
            "default": "",
            "title": "Kind",
            "type": "string"
          },
          "action": {
            "anyOf": [
              {
                "type": "string",
                "x-choices": [
                  "browse_collection",
                  "curate_collection",
                  "generate_learning_path",
                  "show_content_text"
                ]
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Action"
          },
          "url": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Url"
          }
        },
        "required": [
          "label"
        ],
        "title": "ContextPill",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "context_actions": {
        "$ref": "#/$defs/ContextActionsBlock",
        "default": {
          "enabled": true,
          "report_url": "",
          "own_hosts": [],
          "greetings": {},
          "greetings_en": {},
          "pills": {},
          "duplicate_greeting": "",
          "duplicate_greeting_en": "",
          "duplicate_pill_label": "",
          "duplicate_pill_label_en": "",
          "curate_prompt": ""
        }
      }
    },
    "title": "ContextActionsArea",
    "type": "object"
  },
  "01-base/device-config": {
    "additionalProperties": true,
    "properties": {
      "device_max_items": {
        "additionalProperties": {
          "type": "integer"
        },
        "default": {},
        "title": "Device Max Items",
        "type": "object"
      },
      "persona_formality": {
        "additionalProperties": {
          "type": "string"
        },
        "default": {},
        "title": "Persona Formality",
        "type": "object"
      }
    },
    "title": "DeviceConfigArea",
    "type": "object"
  },
  "01-base/display-rules": {
    "$defs": {
      "DisplayRulesBlock": {
        "additionalProperties": true,
        "properties": {
          "inline_documents": {
            "$ref": "#/$defs/InlineDocumentsRules",
            "default": {
              "enabled": true,
              "font_size_percent": 85,
              "per_pattern": {},
              "intro_text": null
            }
          },
          "single_content_box": {
            "$ref": "#/$defs/SingleContentBoxRules",
            "default": {
              "enabled": true,
              "layout": "card",
              "max_count": null
            }
          },
          "groups": {
            "$ref": "#/$defs/GroupsRules",
            "default": {
              "themenseiten_max": 3,
              "sammlungen_max": 3,
              "materialien_max": 3,
              "materialien_max_lernpfad": 5,
              "webseiten_max": 3
            }
          },
          "inline_card_links": {
            "$ref": "#/$defs/InlineCardLinksRules",
            "default": {
              "limit": 3,
              "title_max_chars": 70
            }
          },
          "quick_replies": {
            "$ref": "#/$defs/QuickRepliesRules",
            "default": {
              "max_count": 4,
              "max_chars": 48,
              "inline_fallback_enabled": true
            }
          },
          "prompt_anzeige_konsistenz": {
            "$ref": "#/$defs/PromptAnzeigeKonsistenz",
            "default": {
              "enabled": true,
              "exclude_patterns": []
            }
          },
          "ui_module": {
            "$ref": "#/$defs/UiModulSchalter",
            "default": {
              "aus": [],
              "agent_aus": []
            }
          }
        },
        "title": "DisplayRulesBlock",
        "type": "object"
      },
      "GroupsRules": {
        "additionalProperties": true,
        "properties": {
          "themenseiten_max": {
            "default": 3,
            "maximum": 20,
            "minimum": 1,
            "title": "Themenseiten Max",
            "type": "integer"
          },
          "sammlungen_max": {
            "default": 3,
            "maximum": 20,
            "minimum": 1,
            "title": "Sammlungen Max",
            "type": "integer"
          },
          "materialien_max": {
            "default": 3,
            "maximum": 8,
            "minimum": 1,
            "title": "Materialien Max",
            "type": "integer"
          },
          "materialien_max_lernpfad": {
            "default": 5,
            "maximum": 8,
            "minimum": 1,
            "title": "Materialien Max Lernpfad",
            "type": "integer"
          },
          "webseiten_max": {
            "default": 3,
            "maximum": 30,
            "minimum": 1,
            "title": "Webseiten Max",
            "type": "integer"
          }
        },
        "title": "GroupsRules",
        "type": "object"
      },
      "InlineCardLinksRules": {
        "additionalProperties": true,
        "properties": {
          "limit": {
            "default": 3,
            "maximum": 6,
            "minimum": 1,
            "title": "Limit",
            "type": "integer"
          },
          "title_max_chars": {
            "default": 70,
            "maximum": 200,
            "minimum": 30,
            "title": "Title Max Chars",
            "type": "integer"
          }
        },
        "title": "InlineCardLinksRules",
        "type": "object"
      },
      "InlineDocumentsRules": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "font_size_percent": {
            "default": 85,
            "maximum": 100,
            "minimum": 70,
            "title": "Font Size Percent",
            "type": "integer"
          },
          "per_pattern": {
            "additionalProperties": {
              "type": "boolean"
            },
            "default": {},
            "title": "Per Pattern",
            "type": "object"
          },
          "intro_text": {
            "anyOf": [
              {
                "additionalProperties": {
                  "type": "string"
                },
                "type": "object"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Intro Text"
          }
        },
        "title": "InlineDocumentsRules",
        "type": "object"
      },
      "PromptAnzeigeKonsistenz": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "exclude_patterns": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Exclude Patterns",
            "type": "array"
          }
        },
        "title": "PromptAnzeigeKonsistenz",
        "type": "object"
      },
      "QuickRepliesRules": {
        "additionalProperties": true,
        "properties": {
          "max_count": {
            "default": 4,
            "maximum": 6,
            "minimum": 0,
            "title": "Max Count",
            "type": "integer"
          },
          "max_chars": {
            "default": 48,
            "title": "Max Chars",
            "type": "integer"
          },
          "inline_fallback_enabled": {
            "default": true,
            "title": "Inline Fallback Enabled",
            "type": "boolean"
          }
        },
        "title": "QuickRepliesRules",
        "type": "object"
      },
      "SingleContentBoxRules": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "layout": {
            "default": "card",
            "title": "Layout",
            "type": "string"
          },
          "max_count": {
            "anyOf": [
              {
                "maximum": 8,
                "minimum": 1,
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Max Count"
          }
        },
        "title": "SingleContentBoxRules",
        "type": "object"
      },
      "UiModulSchalter": {
        "additionalProperties": true,
        "description": "Paket U1-f: Studio-Schalter der UI-Module als Ausschalt-Listen (wie ``werkzeuge_aus``);\nfehlt ein Name, ist das Modul an. ``aus``: erscheint in neuen Antworten nicht (kein Werkzeug,\nkein abgeleiteter Block); ``agent_aus``: nur der Agent-Modus bietet es nicht an. Gelesen von\n``config_loader/ui_module.load_ui_modul_schalter`` — NICHT von ``load_display_rules_config``,\ndessen Ergebnis in jeder Antwort mitreist. Gepflegt auf der Studio-Seite „UI-Module“.",
        "properties": {
          "aus": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Aus",
            "type": "array"
          },
          "agent_aus": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Agent Aus",
            "type": "array"
          }
        },
        "title": "UiModulSchalter",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "display_rules": {
        "$ref": "#/$defs/DisplayRulesBlock",
        "default": {
          "inline_documents": {
            "enabled": true,
            "font_size_percent": 85,
            "intro_text": null,
            "per_pattern": {}
          },
          "single_content_box": {
            "enabled": true,
            "layout": "card",
            "max_count": null
          },
          "groups": {
            "materialien_max": 3,
            "materialien_max_lernpfad": 5,
            "sammlungen_max": 3,
            "themenseiten_max": 3,
            "webseiten_max": 3
          },
          "inline_card_links": {
            "limit": 3,
            "title_max_chars": 70
          },
          "quick_replies": {
            "inline_fallback_enabled": true,
            "max_chars": 48,
            "max_count": 4
          },
          "prompt_anzeige_konsistenz": {
            "enabled": true,
            "exclude_patterns": []
          },
          "ui_module": {
            "agent_aus": [],
            "aus": []
          }
        }
      }
    },
    "title": "DisplayRulesArea",
    "type": "object"
  },
  "01-base/engine": {
    "$defs": {
      "AgentLimits": {
        "additionalProperties": true,
        "description": "Die Deckel der Agent-Schleife.\n\nAlle vier sind nötig, weil ein MCP-Aufruf gemessen bis 23 s steht: ohne Frist\nkönnte ein Lauf mit 20 Iterationen zehn Minuten dauern, ohne Budget beliebig\nviel kosten. ``ge``/``le`` sind kein Zierrat — das Studio schreibt über\n``PUT /config/data/{area}`` direkt gegen dieses Modell, und eine Frist von 0 s\nbeendete jeden Lauf vor dem ersten Werkzeug.\n\n**Am 2026-08-18 angehoben (Nutzer-Entscheid): 12/90/60k → 20/300/400k.** Die\ndrei mussten GEMEINSAM steigen, sonst wäre die Anhebung eine Zusage ohne\nDeckung: gemessen kostete ein Hybrid-Zug ~15 300 Token je Runde (die Kette\nwächst, der Prompt wird jede Runde neu berechnet) und ein Werkzeug-Aufruf bis\n23 s. Mit 20 Runden, aber alter Frist wäre nach ~5 Runden Schluss gewesen, mit\naltem Budget nach ~4 — der neue Wert stünde in der Konfiguration und käme nie\nzum Tragen. Genau diese Falle hatte das Budget am 2026-08-17 schon einmal\ngestellt.\n\n**Der Preis steht hier, nicht nur im Log:** der Kosten-Deckel je Zug steigt\ndamit auf das Sechsfache des ursprünglichen Wertes. Wer ihn kleiner braucht,\nstellt ihn im Studio je Anlage ein — dieser Wert ist die Vorgabe, keine\nObergrenze der Vernunft.",
        "properties": {
          "max_iterations": {
            "default": 30,
            "maximum": 50,
            "minimum": 1,
            "title": "Max Iterations",
            "type": "integer"
          },
          "deadline_s": {
            "default": 900,
            "maximum": 1800,
            "minimum": 5,
            "title": "Deadline S",
            "type": "integer"
          },
          "token_budget": {
            "default": 900000,
            "minimum": 1000,
            "title": "Token Budget",
            "type": "integer"
          },
          "write_mode": {
            "default": "propose",
            "enum": [
              "propose",
              "execute"
            ],
            "title": "Write Mode",
            "type": "string"
          },
          "anonymous": {
            "$ref": "#/$defs/AnonymousLimits",
            "default": {
              "max_iterations": 30,
              "deadline_s": 900,
              "token_budget": 900000
            }
          }
        },
        "title": "AgentLimits",
        "type": "object"
      },
      "AgentRolle": {
        "additionalProperties": true,
        "description": "Rolle und Grenzen des Agenten (AG-3): was der Betreiber im Studio setzt.\n\nDie Arbeitsweise im Einzelnen setzt die Redaktion im Repositorium (der\nMaster-Skill); der Kopf aus diesen Feldern steht davor und geht ihm vor\n(``services/agent_kopf``). ``schutzregeln`` sind Kennungen aus\n``01-base/guardrails``: nur diese gelten für den Agenten. Die übrigen sind\nArbeitsregeln der Muster-Maschine (etwa „max. 5 Treffer\"), die die Schleife\neher bremsen.",
        "properties": {
          "rolle": {
            "default": "Du bist Boerdi, der Assistent von WirLernenOnline (WLO). Du sprichst mit einem Menschen im Chat — kurz, freundlich und ohne Floskeln.\n\nArbeitsweise: Hole dir die Tatsachen mit den Werkzeugen, statt sie aus dem Gedächtnis zu behaupten. Steht in einer Sammlung ein Skill zu deiner Aufgabe, halte dich daran. Nenne, worauf du dich stützt, und sage ausdrücklich, was du NICHT prüfen konntest.\n\nAntwortform: Fragt jemand nach Material, suche zuerst mit dem, was du weißt (Thema, Fach, Klassenstufe, Anlass) — die Treffer erscheinen als Karten; eine Rückfrage höchstens danach. Ein eigenes Material erstellst du nur, wenn es verlangt ist oder im Bestand nichts passt — dann sag, dass es selbst erstellt ist. Wird ein fertiges Ergebnis verlangt (ein erstelltes Material, eine Stunden- oder Lernpfad-Planung, der Volltext eines Materials), liefere es mit ui_inhaltsrahmen als Box; fehlt ein fertiger Lernpfad oder Stundenablauf, stelle ihn aus den Treffern zusammen.",
            "title": "Rolle",
            "type": "string",
            "x-widget": "textarea"
          },
          "schutzregeln": {
            "default": [
              "R-05",
              "R-08",
              "R-13",
              "R-15"
            ],
            "items": {
              "type": "string",
              "x-catalog": "guardrails"
            },
            "title": "Schutzregeln",
            "type": "array"
          }
        },
        "title": "AgentRolle",
        "type": "object"
      },
      "AnonymousLimits": {
        "additionalProperties": true,
        "description": "Engere Deckel für Züge ohne angemeldete Person (AG-6, Entscheid D-9).\n\nJeder Client wählt die Maschine über die Kopfzeile ``X-Boerdi-Engine``; ohne\ndiese Deckel gelten für einen anonymen Zug dieselben wie für eine angemeldete\nEinbettung. **Vorbelegt mit den aktuellen Werten** (Nutzer, 2026-09-27: nicht\nhart deckeln, aber im Studio anbieten) — die Vorgabe ändert also nichts.\nAngewandt als Minimum (``services/agent_deckel``): ein Wert über dem normalen\nDeckel hebt nichts an, ein geleertes Feld heißt „wie angemeldet\". Grenzen wie\ndort, aus demselben Grund (das Studio schreibt direkt gegen dieses Modell).",
        "properties": {
          "max_iterations": {
            "anyOf": [
              {
                "maximum": 50,
                "minimum": 1,
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": 30,
            "title": "Max Iterations"
          },
          "deadline_s": {
            "anyOf": [
              {
                "maximum": 1800,
                "minimum": 5,
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": 900,
            "title": "Deadline S"
          },
          "token_budget": {
            "anyOf": [
              {
                "minimum": 1000,
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": 900000,
            "title": "Token Budget"
          }
        },
        "title": "AnonymousLimits",
        "type": "object"
      },
      "Betrieb": {
        "additionalProperties": true,
        "description": "Schalter des laufenden Betriebs (Paket 7, S1–S3, Nutzer-Entscheid 2026-10-09).\n\nBis Paket 7 reine Umgebungsvariablen; hier wirken sie ohne Neustart. Ist die\nUmgebungsvariable gesetzt, gilt sie (``services/betriebsschalter``).",
        "properties": {
          "fast_modus": {
            "default": false,
            "title": "Fast Modus",
            "type": "boolean"
          },
          "token_streaming": {
            "default": true,
            "title": "Token Streaming",
            "type": "boolean"
          },
          "agent_schnellantworten": {
            "default": true,
            "title": "Agent Schnellantworten",
            "type": "boolean"
          },
          "gastkonto_schreibt": {
            "default": false,
            "title": "Gastkonto Schreibt",
            "type": "boolean"
          }
        },
        "title": "Betrieb",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "description": "Der Umschalter, die Deckel der Agent-Schleife und ihre Rolle (AG-3),\ndazu die Skill-Brücke der Muster-Maschine (E-6) und die Betriebsschalter\n(Paket 7).",
    "properties": {
      "mode": {
        "default": "pattern",
        "enum": [
          "pattern",
          "agent"
        ],
        "title": "Mode",
        "type": "string"
      },
      "agent": {
        "$ref": "#/$defs/AgentLimits",
        "default": {
          "max_iterations": 30,
          "deadline_s": 900,
          "token_budget": 900000,
          "write_mode": "propose",
          "anonymous": {
            "deadline_s": 900,
            "max_iterations": 30,
            "token_budget": 900000
          }
        }
      },
      "agent_rolle": {
        "$ref": "#/$defs/AgentRolle",
        "default": {
          "rolle": "Du bist Boerdi, der Assistent von WirLernenOnline (WLO). Du sprichst mit einem Menschen im Chat — kurz, freundlich und ohne Floskeln.\n\nArbeitsweise: Hole dir die Tatsachen mit den Werkzeugen, statt sie aus dem Gedächtnis zu behaupten. Steht in einer Sammlung ein Skill zu deiner Aufgabe, halte dich daran. Nenne, worauf du dich stützt, und sage ausdrücklich, was du NICHT prüfen konntest.\n\nAntwortform: Fragt jemand nach Material, suche zuerst mit dem, was du weißt (Thema, Fach, Klassenstufe, Anlass) — die Treffer erscheinen als Karten; eine Rückfrage höchstens danach. Ein eigenes Material erstellst du nur, wenn es verlangt ist oder im Bestand nichts passt — dann sag, dass es selbst erstellt ist. Wird ein fertiges Ergebnis verlangt (ein erstelltes Material, eine Stunden- oder Lernpfad-Planung, der Volltext eines Materials), liefere es mit ui_inhaltsrahmen als Box; fehlt ein fertiger Lernpfad oder Stundenablauf, stelle ihn aus den Treffern zusammen.",
          "schutzregeln": [
            "R-05",
            "R-08",
            "R-13",
            "R-15"
          ]
        }
      },
      "betrieb": {
        "$ref": "#/$defs/Betrieb",
        "default": {
          "fast_modus": false,
          "token_streaming": true,
          "agent_schnellantworten": true,
          "gastkonto_schreibt": false
        }
      },
      "muster_skills": {
        "default": false,
        "title": "Muster Skills",
        "type": "boolean"
      },
      "werkzeuge_aus": {
        "default": [],
        "items": {
          "type": "string",
          "x-choices": [
            "wissen_suchen",
            "dokument_lesen",
            "ui_inhaltsrahmen",
            "liefere_ergebnis"
          ]
        },
        "title": "Werkzeuge Aus",
        "type": "array"
      }
    },
    "title": "EngineArea",
    "type": "object"
  },
  "04-entities/entities": {
    "$defs": {
      "EntityDef": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "type": {
            "default": "",
            "title": "Type",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "examples": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Examples",
            "type": "array"
          },
          "positive_examples": {
            "default": [],
            "items": {
              "additionalProperties": true,
              "type": "object"
            },
            "title": "Positive Examples",
            "type": "array"
          },
          "negative_examples": {
            "default": [],
            "items": {
              "additionalProperties": true,
              "type": "object"
            },
            "title": "Negative Examples",
            "type": "array"
          },
          "discriminators": {
            "default": [],
            "items": {
              "additionalProperties": true,
              "type": "object"
            },
            "title": "Discriminators",
            "type": "array"
          }
        },
        "required": [
          "id"
        ],
        "title": "EntityDef",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "entities": {
        "default": [],
        "items": {
          "$ref": "#/$defs/EntityDef"
        },
        "title": "Entities",
        "type": "array"
      },
      "accumulation_rules": {
        "additionalProperties": {
          "type": "string"
        },
        "default": {},
        "title": "Accumulation Rules",
        "type": "object"
      }
    },
    "title": "EntitiesArea",
    "type": "object"
  },
  "eval/gold-flows": {
    "$defs": {
      "GoldFlow": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "default": "",
            "title": "Id",
            "type": "string"
          },
          "zielgruppe": {
            "default": "",
            "title": "Zielgruppe",
            "type": "string",
            "x-catalog": "personas"
          },
          "persona": {
            "default": "",
            "title": "Persona",
            "type": "string",
            "x-catalog": "personas"
          },
          "title": {
            "default": "",
            "title": "Title",
            "type": "string"
          },
          "erwartung": {
            "default": "",
            "title": "Erwartung",
            "type": "string",
            "x-widget": "textarea"
          },
          "intents": {
            "default": [],
            "items": {
              "type": "string",
              "x-catalog": "intents"
            },
            "title": "Intents",
            "type": "array"
          },
          "turns": {
            "default": [],
            "items": {
              "$ref": "#/$defs/GoldTurn"
            },
            "title": "Turns",
            "type": "array"
          },
          "environment": {
            "additionalProperties": true,
            "default": {},
            "title": "Environment",
            "type": "object"
          },
          "auf_abruf": {
            "default": false,
            "title": "Auf Abruf",
            "type": "boolean"
          }
        },
        "title": "GoldFlow",
        "type": "object"
      },
      "GoldTurn": {
        "additionalProperties": true,
        "properties": {
          "message": {
            "default": "",
            "title": "Message",
            "type": "string",
            "x-widget": "textarea"
          },
          "anwendungsfall": {
            "default": "",
            "title": "Anwendungsfall",
            "type": "string",
            "x-choices": [
              "suchen",
              "zusammenstellen",
              "erzeugen",
              "ueberarbeiten",
              "zeigen",
              "erklaeren",
              "wlo_wissen",
              "orientieren",
              "kuratieren",
              "rueckmeldung",
              "schutz",
              "sonstiges"
            ]
          },
          "expect": {
            "additionalProperties": true,
            "default": {},
            "title": "Expect",
            "type": "object"
          }
        },
        "title": "GoldTurn",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "version": {
        "default": 1,
        "title": "Version",
        "type": "integer"
      },
      "flows": {
        "default": [],
        "items": {
          "$ref": "#/$defs/GoldFlow"
        },
        "title": "Flows",
        "type": "array"
      }
    },
    "title": "GoldFlowsArea",
    "type": "object"
  },
  "01-base/guide-mode": {
    "$defs": {
      "GuideModeBlock": {
        "additionalProperties": true,
        "properties": {
          "max_guide_targets_per_turn": {
            "default": 5,
            "title": "Max Guide Targets Per Turn",
            "type": "integer"
          },
          "max_guide_quick_replies": {
            "default": 2,
            "maximum": 3,
            "minimum": 1,
            "title": "Max Guide Quick Replies",
            "type": "integer"
          },
          "url_fields_priority": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Url Fields Priority",
            "type": "array"
          },
          "allowed_hosts": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Allowed Hosts",
            "type": "array"
          },
          "trusted_domains": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Trusted Domains",
            "type": "array"
          }
        },
        "title": "GuideModeBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "guide_mode": {
        "$ref": "#/$defs/GuideModeBlock",
        "default": {
          "max_guide_targets_per_turn": 5,
          "max_guide_quick_replies": 2,
          "url_fields_priority": [],
          "allowed_hosts": [],
          "trusted_domains": []
        }
      }
    },
    "title": "GuideModeArea",
    "type": "object"
  },
  "02-domain/guide-rules": {
    "$defs": {
      "MessageRule": {
        "additionalProperties": true,
        "properties": {
          "pattern": {
            "default": "",
            "title": "Pattern",
            "type": "string",
            "x-widget": "textarea"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "label_en": {
            "default": "",
            "title": "Label En",
            "type": "string"
          },
          "url": {
            "default": "",
            "title": "Url",
            "type": "string"
          },
          "priority": {
            "default": 50,
            "title": "Priority",
            "type": "integer"
          }
        },
        "title": "MessageRule",
        "type": "object"
      },
      "RagAreaRule": {
        "additionalProperties": true,
        "properties": {
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "url": {
            "default": "",
            "title": "Url",
            "type": "string"
          },
          "brand_pattern": {
            "default": "",
            "title": "Brand Pattern",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "RagAreaRule",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "message_rules": {
        "default": [],
        "items": {
          "$ref": "#/$defs/MessageRule"
        },
        "title": "Message Rules",
        "type": "array"
      },
      "rag_area_rules": {
        "additionalProperties": {
          "$ref": "#/$defs/RagAreaRule"
        },
        "default": {},
        "title": "Rag Area Rules",
        "type": "object"
      }
    },
    "title": "GuideRulesArea",
    "type": "object"
  },
  "01-base/header-nav": {
    "$defs": {
      "HeaderNavBlock": {
        "additionalProperties": true,
        "properties": {
          "buttons": {
            "default": [],
            "items": {
              "$ref": "#/$defs/NavButton"
            },
            "title": "Buttons",
            "type": "array"
          }
        },
        "title": "HeaderNavBlock",
        "type": "object"
      },
      "NavButton": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "label_en": {
            "default": "",
            "title": "Label En",
            "type": "string"
          },
          "icon": {
            "default": "explore",
            "title": "Icon",
            "type": "string"
          },
          "url": {
            "default": "",
            "title": "Url",
            "type": "string"
          },
          "new_tab": {
            "default": false,
            "title": "New Tab",
            "type": "boolean"
          }
        },
        "required": [
          "id"
        ],
        "title": "NavButton",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "header_nav": {
        "$ref": "#/$defs/HeaderNavBlock",
        "default": {
          "buttons": []
        }
      }
    },
    "title": "HeaderNavArea",
    "type": "object"
  },
  "04-intents/intents": {
    "$defs": {
      "IntentDef": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "examples": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Examples",
            "type": "array"
          },
          "trigger_verbs": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Trigger Verbs",
            "type": "array"
          },
          "negative_triggers": {
            "default": [],
            "items": {
              "$ref": "#/$defs/NegativeTrigger"
            },
            "title": "Negative Triggers",
            "type": "array"
          },
          "discriminators": {
            "default": [],
            "items": {
              "additionalProperties": true,
              "type": "object"
            },
            "title": "Discriminators",
            "type": "array"
          }
        },
        "required": [
          "id"
        ],
        "title": "IntentDef",
        "type": "object"
      },
      "NegativeTrigger": {
        "additionalProperties": true,
        "properties": {
          "phrase": {
            "default": "",
            "title": "Phrase",
            "type": "string",
            "x-widget": "textarea"
          },
          "redirect_to": {
            "default": "",
            "title": "Redirect To",
            "type": "string"
          },
          "rationale": {
            "default": "",
            "title": "Rationale",
            "type": "string",
            "x-widget": "textarea"
          },
          "when": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "When"
          }
        },
        "title": "NegativeTrigger",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "intents": {
        "default": [],
        "items": {
          "$ref": "#/$defs/IntentDef"
        },
        "title": "Intents",
        "type": "array"
      }
    },
    "title": "IntentsArea",
    "type": "object"
  },
  "01-base/kestra-flows": {
    "$defs": {
      "KestraFlowsSettings": {
        "additionalProperties": true,
        "description": "Die freigegebenen Flows — leer: es gelten die der Server-Umgebung (``B_API_JOBS_FLOWS``).",
        "properties": {
          "an": {
            "default": true,
            "title": "An",
            "type": "boolean"
          },
          "flows": {
            "default": [],
            "items": {
              "maxLength": 201,
              "pattern": "^[A-Za-z0-9_.\\-]{1,100}(/[A-Za-z0-9_.\\-]{1,100})?$",
              "type": "string",
              "x-catalog": "kestra_flows"
            },
            "maxItems": 50,
            "title": "Flows",
            "type": "array"
          },
          "schreibende_flows": {
            "default": [],
            "items": {
              "maxLength": 201,
              "pattern": "^[A-Za-z0-9_.\\-]{1,100}(/[A-Za-z0-9_.\\-]{1,100})?$",
              "type": "string",
              "x-catalog": "ablauf_flows"
            },
            "maxItems": 50,
            "title": "Schreibende Flows",
            "type": "array"
          }
        },
        "title": "KestraFlowsSettings",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "kestra": {
        "$ref": "#/$defs/KestraFlowsSettings",
        "default": {
          "an": true,
          "flows": [],
          "schreibende_flows": []
        }
      }
    },
    "title": "KestraFlowsArea",
    "type": "object"
  },
  "01-base/base-persona": {
    "$defs": {
      "LayerDocFrontmatter": {
        "additionalProperties": true,
        "properties": {
          "element": {
            "default": "",
            "title": "Element",
            "type": "string"
          },
          "variant": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Variant"
          },
          "id": {
            "default": "",
            "title": "Id",
            "type": "string"
          },
          "layer": {
            "anyOf": [
              {
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Layer"
          },
          "priority": {
            "anyOf": [
              {
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Priority"
          },
          "always_active": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Always Active"
          },
          "version": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Version"
          }
        },
        "title": "LayerDocFrontmatter",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "frontmatter": {
        "$ref": "#/$defs/LayerDocFrontmatter",
        "default": {
          "element": "",
          "variant": null,
          "id": "",
          "layer": null,
          "priority": null,
          "always_active": null,
          "version": null
        }
      },
      "body": {
        "default": "",
        "title": "Body",
        "type": "string",
        "x-primary": true,
        "x-widget": "textarea"
      }
    },
    "title": "LayerDocArea",
    "type": "object"
  },
  "05-knowledge/mcp-servers": {
    "$defs": {
      "McpServer": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "name": {
            "default": "",
            "title": "Name",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "url": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Url"
          },
          "vertrag": {
            "default": "",
            "title": "Vertrag",
            "type": "string",
            "x-choices": [
              "auto",
              "wlo-1.8",
              "core"
            ]
          },
          "tools": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Tools",
            "type": "array"
          },
          "werkzeuge_aus": {
            "anyOf": [
              {
                "items": {
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Werkzeuge Aus"
          },
          "tool_schemas": {
            "default": [],
            "items": {
              "$ref": "#/$defs/McpWerkzeugSchema"
            },
            "title": "Tool Schemas",
            "type": "array"
          },
          "werkzeugauswahl": {
            "default": false,
            "title": "Werkzeugauswahl",
            "type": "boolean"
          }
        },
        "required": [
          "id"
        ],
        "title": "McpServer",
        "type": "object"
      },
      "McpWerkzeugSchema": {
        "additionalProperties": true,
        "description": "Ein Werkzeug eines weiteren Servers, übernommen beim Verbinden im Studio (Paket 11, E).\nAngeboten wird es, solange es nicht abgewählt ist (``werkzeuge_aus``, Nutzer-Entscheid\n2026-12-04) — bei Alt-Einträgen ohne ``werkzeugauswahl`` nur mit ``read_only``\n(``domain/fremdwerkzeug``).",
        "properties": {
          "name": {
            "title": "Name",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "input_schema": {
            "additionalProperties": true,
            "default": {},
            "title": "Input Schema",
            "type": "object"
          },
          "read_only": {
            "default": false,
            "title": "Read Only",
            "type": "boolean"
          }
        },
        "required": [
          "name"
        ],
        "title": "McpWerkzeugSchema",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "servers": {
        "default": [],
        "items": {
          "$ref": "#/$defs/McpServer"
        },
        "title": "Servers",
        "type": "array"
      }
    },
    "title": "McpServersArea",
    "type": "object"
  },
  "03-patterns": {
    "$defs": {
      "PatternDiscriminator": {
        "additionalProperties": true,
        "properties": {
          "vs": {
            "default": "",
            "title": "Vs",
            "type": "string"
          },
          "rule": {
            "default": "",
            "title": "Rule",
            "type": "string",
            "x-widget": "textarea"
          },
          "example": {
            "default": "",
            "title": "Example",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "PatternDiscriminator",
        "type": "object"
      },
      "PatternFrontmatter": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "default": "",
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "short_purpose": {
            "default": "",
            "title": "Short Purpose",
            "type": "string",
            "x-widget": "textarea"
          },
          "priority": {
            "default": 50,
            "title": "Priority",
            "type": "integer"
          },
          "default_tone": {
            "default": "",
            "title": "Default Tone",
            "type": "string"
          },
          "default_length": {
            "default": "",
            "title": "Default Length",
            "type": "string"
          },
          "response_type": {
            "default": "",
            "title": "Response Type",
            "type": "string"
          },
          "core_rule": {
            "default": "",
            "title": "Core Rule",
            "type": "string",
            "x-widget": "textarea"
          },
          "when_to_use": {
            "default": [],
            "items": {
              "type": "string",
              "x-widget": "textarea"
            },
            "title": "When To Use",
            "type": "array"
          },
          "when_not_to_use": {
            "default": [],
            "items": {
              "type": "string",
              "x-widget": "textarea"
            },
            "title": "When Not To Use",
            "type": "array"
          },
          "trigger_phrases": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Trigger Phrases",
            "type": "array"
          },
          "discriminators": {
            "default": [],
            "items": {
              "$ref": "#/$defs/PatternDiscriminator"
            },
            "title": "Discriminators",
            "type": "array"
          },
          "output_mode": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Output Mode"
          },
          "sources": {
            "anyOf": [
              {
                "items": {
                  "type": "string",
                  "x-choices": [
                    "llm",
                    "mcp",
                    "rag"
                  ]
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Sources",
            "x-vorgabe": true
          },
          "rag_areas": {
            "anyOf": [
              {
                "items": {
                  "type": "string",
                  "x-catalog": "rag_areas"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Rag Areas",
            "x-vorgabe": true
          },
          "tools": {
            "anyOf": [
              {
                "items": {
                  "type": "string",
                  "x-catalog": "tools"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Tools"
          },
          "ui_module": {
            "anyOf": [
              {
                "items": {
                  "type": "string",
                  "x-catalog": "ui_module"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Ui Module",
            "x-vorgabe": true
          },
          "precondition_slots": {
            "anyOf": [
              {
                "items": {
                  "type": "string",
                  "x-catalog": "entities"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Precondition Slots"
          },
          "card_text_link_required": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Card Text Link Required"
          },
          "quick_replies_mode": {
            "anyOf": [
              {
                "type": "string",
                "x-choices": [
                  "exact",
                  "speculative",
                  "none"
                ]
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Quick Replies Mode"
          },
          "forbidden_phrases": {
            "anyOf": [
              {
                "items": {
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Forbidden Phrases"
          },
          "anti_patterns": {
            "anyOf": [
              {
                "items": {
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Anti Patterns"
          }
        },
        "title": "PatternFrontmatter",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "frontmatter": {
        "$ref": "#/$defs/PatternFrontmatter",
        "default": {
          "id": "",
          "label": "",
          "short_purpose": "",
          "priority": 50,
          "default_tone": "",
          "default_length": "",
          "response_type": "",
          "core_rule": "",
          "when_to_use": [],
          "when_not_to_use": [],
          "trigger_phrases": [],
          "discriminators": [],
          "output_mode": null,
          "sources": null,
          "rag_areas": null,
          "tools": null,
          "ui_module": null,
          "precondition_slots": null,
          "card_text_link_required": null,
          "quick_replies_mode": null,
          "forbidden_phrases": null,
          "anti_patterns": null
        }
      },
      "body": {
        "default": "",
        "title": "Body",
        "type": "string",
        "x-widget": "textarea"
      }
    },
    "title": "PatternArea",
    "type": "object"
  },
  "04-personas": {
    "$defs": {
      "AntiMarker": {
        "additionalProperties": true,
        "properties": {
          "phrase": {
            "default": "",
            "title": "Phrase",
            "type": "string",
            "x-widget": "textarea"
          },
          "redirect_to": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Redirect To"
          },
          "rationale": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Rationale",
            "x-widget": "textarea"
          },
          "when": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "When"
          }
        },
        "title": "AntiMarker",
        "type": "object"
      },
      "PersonaDiscriminator": {
        "additionalProperties": true,
        "properties": {
          "vs": {
            "default": "",
            "title": "Vs",
            "type": "string"
          },
          "rule": {
            "default": "",
            "title": "Rule",
            "type": "string",
            "x-widget": "textarea"
          },
          "example_a": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Example A"
          },
          "example_b": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Example B"
          }
        },
        "title": "PersonaDiscriminator",
        "type": "object"
      },
      "PersonaFrontmatter": {
        "additionalProperties": true,
        "properties": {
          "element": {
            "default": "",
            "title": "Element",
            "type": "string"
          },
          "id": {
            "default": "",
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "tone": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Tone"
          },
          "length_bias": {
            "anyOf": [
              {
                "maximum": 0.3,
                "minimum": -0.3,
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Length Bias",
            "x-step": 0.05,
            "x-thresholds": [
              -0.15,
              0.15
            ],
            "x-widget": "slider"
          },
          "formality": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Formality"
          },
          "card_text_mode": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Card Text Mode"
          },
          "override": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Override"
          },
          "positive_markers": {
            "anyOf": [
              {
                "items": {
                  "type": "string"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Positive Markers"
          },
          "anti_markers": {
            "default": [],
            "items": {
              "$ref": "#/$defs/AntiMarker"
            },
            "title": "Anti Markers",
            "type": "array"
          },
          "discriminators": {
            "default": [],
            "items": {
              "$ref": "#/$defs/PersonaDiscriminator"
            },
            "title": "Discriminators",
            "type": "array"
          },
          "goals": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Goals",
            "type": "array"
          },
          "rules": {
            "default": [],
            "items": {
              "type": "string",
              "x-widget": "textarea"
            },
            "title": "Rules",
            "type": "array"
          },
          "typical_intents": {
            "default": [],
            "items": {
              "type": "string",
              "x-catalog": "intents"
            },
            "title": "Typical Intents",
            "type": "array"
          }
        },
        "title": "PersonaFrontmatter",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "frontmatter": {
        "$ref": "#/$defs/PersonaFrontmatter",
        "default": {
          "element": "",
          "id": "",
          "label": "",
          "description": "",
          "tone": null,
          "length_bias": null,
          "formality": null,
          "card_text_mode": null,
          "override": null,
          "positive_markers": null,
          "anti_markers": [],
          "discriminators": [],
          "goals": [],
          "rules": [],
          "typical_intents": []
        }
      },
      "body": {
        "default": "",
        "title": "Body",
        "type": "string",
        "x-primary": true,
        "x-widget": "textarea"
      }
    },
    "title": "PersonaArea",
    "type": "object"
  },
  "01-base/placeholder-topics": {
    "additionalProperties": true,
    "properties": {
      "placeholder_topics": {
        "default": [],
        "items": {
          "type": "string"
        },
        "title": "Placeholder Topics",
        "type": "array"
      },
      "min_topic_length": {
        "default": 3,
        "title": "Min Topic Length",
        "type": "integer"
      }
    },
    "title": "PlaceholderTopicsArea",
    "type": "object"
  },
  "01-base/policy": {
    "$defs": {
      "PolicyRule": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "match": {
            "additionalProperties": true,
            "default": {},
            "title": "Match",
            "type": "object"
          },
          "effect": {
            "additionalProperties": true,
            "default": {},
            "title": "Effect",
            "type": "object"
          }
        },
        "required": [
          "id"
        ],
        "title": "PolicyRule",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "rules": {
        "default": [],
        "items": {
          "$ref": "#/$defs/PolicyRule"
        },
        "title": "Rules",
        "type": "array"
      }
    },
    "title": "PolicyArea",
    "type": "object"
  },
  "01-base/pricing": {
    "$defs": {
      "ModelPrice": {
        "additionalProperties": true,
        "description": "Preise eines Modells je 1 Mio. Token.\n\nAlle drei auf 0 heißt **nicht gepflegt** und ausdrücklich nicht „kostenlos\"\n— die Auslegung trifft ``domain/pricing.resolve_model_price``.\n\nFür Reasoning gibt es keinen eigenen Preis: die Anbieter berechnen es zum\nAusgabepreis, es steckt also schon in ``output``.",
        "properties": {
          "input": {
            "default": 0.0,
            "minimum": 0,
            "title": "Input",
            "type": "number"
          },
          "cached_input": {
            "default": 0.0,
            "minimum": 0,
            "title": "Cached Input",
            "type": "number"
          },
          "output": {
            "default": 0.0,
            "minimum": 0,
            "title": "Output",
            "type": "number"
          }
        },
        "title": "ModelPrice",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "description": "Währung und Preise der Tafel.\n\n``currency`` ist ein ISO-4217-Code (drei Buchstaben), keine freie Angabe:\ndie Kostenschau reicht ihn an ``Intl.NumberFormat`` weiter, und das wirft\nbei allem anderen einen ``RangeError``, der die ganze Ansicht leerte.\nDer Rückfall dort (Zahl plus roher Code) bleibt für den Weg am Studio\nvorbei — ``seed_io.import_tree`` schreibt ungeprüft, genau wie bei\n``ge=0``. Gross- und Kleinschreibung ist egal; ``Intl`` nimmt beide.",
    "properties": {
      "currency": {
        "default": "EUR",
        "pattern": "^[A-Za-z]{3}$",
        "title": "Currency",
        "type": "string"
      },
      "models": {
        "additionalProperties": {
          "$ref": "#/$defs/ModelPrice"
        },
        "default": {},
        "title": "Models",
        "type": "object"
      }
    },
    "title": "PricingArea",
    "type": "object"
  },
  "01-base/privacy-config": {
    "$defs": {
      "PrivacyLoggingBlock": {
        "additionalProperties": true,
        "properties": {
          "messages": {
            "default": true,
            "title": "Messages",
            "type": "boolean"
          },
          "memory": {
            "default": true,
            "title": "Memory",
            "type": "boolean"
          },
          "quality": {
            "default": true,
            "title": "Quality",
            "type": "boolean"
          },
          "safety": {
            "default": true,
            "title": "Safety",
            "type": "boolean",
            "x-fixed": true
          },
          "retention_days": {
            "default": 30,
            "minimum": 0,
            "title": "Retention Days",
            "type": "integer"
          },
          "vorgang_tage": {
            "default": 3,
            "maximum": 30,
            "minimum": 1,
            "title": "Vorgang Tage",
            "type": "integer"
          }
        },
        "title": "PrivacyLoggingBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "logging": {
        "$ref": "#/$defs/PrivacyLoggingBlock",
        "default": {
          "messages": true,
          "memory": true,
          "quality": true,
          "safety": true,
          "retention_days": 30,
          "vorgang_tage": 3
        }
      }
    },
    "title": "PrivacyConfigArea",
    "type": "object"
  },
  "01-base/quality-log-config": {
    "$defs": {
      "QualityAlertsBlock": {
        "additionalProperties": true,
        "properties": {
          "tight_race_threshold": {
            "default": 0.0,
            "title": "Tight Race Threshold",
            "type": "number"
          },
          "degradation_rate_warn": {
            "default": 0.0,
            "title": "Degradation Rate Warn",
            "type": "number"
          },
          "empty_entity_rate_warn": {
            "default": 0.0,
            "title": "Empty Entity Rate Warn",
            "type": "number"
          }
        },
        "title": "QualityAlertsBlock",
        "type": "object"
      },
      "QualityLoggingBlock": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "retention_days": {
            "default": 180,
            "minimum": 0,
            "title": "Retention Days",
            "type": "integer"
          }
        },
        "title": "QualityLoggingBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "logging": {
        "$ref": "#/$defs/QualityLoggingBlock",
        "default": {
          "enabled": true,
          "retention_days": 180
        }
      },
      "alerts": {
        "$ref": "#/$defs/QualityAlertsBlock",
        "default": {
          "tight_race_threshold": 0.0,
          "degradation_rate_warn": 0.0,
          "empty_entity_rate_warn": 0.0
        }
      }
    },
    "title": "QualityLogConfigArea",
    "type": "object"
  },
  "05-knowledge/rag-config": {
    "$defs": {
      "RagAreaDef": {
        "additionalProperties": true,
        "properties": {
          "mode": {
            "default": "",
            "title": "Mode",
            "type": "string",
            "x-choices": [
              "always",
              "on-demand"
            ]
          },
          "description": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Description",
            "x-widget": "textarea"
          },
          "agent": {
            "default": true,
            "title": "Agent",
            "type": "boolean"
          }
        },
        "title": "RagAreaDef",
        "type": "object"
      }
    },
    "additionalProperties": {
      "$ref": "#/$defs/RagAreaDef"
    },
    "title": "RagConfigArea",
    "type": "object"
  },
  "01-base/rag-retrieval": {
    "$defs": {
      "RagAbruf": {
        "additionalProperties": true,
        "description": "Werte der Wissenssuche, gelesen von ``rag/retrieval.get_retrieval_settings``.\n\nLeer = die Vorgabe des Codes (``_RAG_DEFAULTS``: 10 / 0,30 / 3000); eine\ngesetzte Umgebungsvariable (``RAG_TOP_K`` …) geht vor. Grenzen und Typen sind\ndie des Lesers — bis Paket 7 fiel ein Wert außerhalb still auf die Vorgabe\nzurück, bis Paket 9 einer im falschen Typ (``\"20\"``, ``True``): darum streng.",
        "properties": {
          "top_k": {
            "anyOf": [
              {
                "maximum": 50,
                "minimum": 1,
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Top K"
          },
          "min_score": {
            "anyOf": [
              {
                "maximum": 1,
                "minimum": 0,
                "type": "number"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Min Score"
          },
          "max_chars_per_area": {
            "anyOf": [
              {
                "minimum": 0,
                "type": "integer"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Max Chars Per Area"
          }
        },
        "title": "RagAbruf",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "description": "``01-base/rag-retrieval`` (Paket 7, P4): gelesen schon immer, pflegbar erst\nmit diesem Modell (ST-5 Befund 2).",
    "properties": {
      "retrieval": {
        "$ref": "#/$defs/RagAbruf",
        "default": {
          "top_k": null,
          "min_score": null,
          "max_chars_per_area": null
        }
      }
    },
    "title": "RagRetrievalArea",
    "type": "object"
  },
  "01-base/safety-config": {
    "$defs": {
      "EscalationBlock": {
        "additionalProperties": true,
        "properties": {
          "mode": {
            "default": "",
            "title": "Mode",
            "type": "string",
            "x-choices": [
              "off",
              "smart",
              "always"
            ]
          },
          "legal_classifier": {
            "default": true,
            "title": "Legal Classifier",
            "type": "boolean"
          },
          "thresholds": {
            "additionalProperties": {
              "type": "number"
            },
            "default": {},
            "title": "Thresholds",
            "type": "object"
          },
          "hard_block_categories": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Hard Block Categories",
            "type": "array"
          },
          "downgrade_false_positives": {
            "default": true,
            "title": "Downgrade False Positives",
            "type": "boolean"
          }
        },
        "title": "EscalationBlock",
        "type": "object"
      },
      "RateLimitWindow": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "requests_per_minute": {
            "default": 0,
            "title": "Requests Per Minute",
            "type": "integer"
          },
          "requests_per_hour": {
            "default": 0,
            "title": "Requests Per Hour",
            "type": "integer"
          }
        },
        "title": "RateLimitWindow",
        "type": "object"
      },
      "RateLimitsBlock": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": false,
            "title": "Enabled",
            "type": "boolean"
          },
          "per_session": {
            "$ref": "#/$defs/RateLimitWindow",
            "default": {
              "enabled": true,
              "requests_per_minute": 0,
              "requests_per_hour": 0
            }
          },
          "per_ip": {
            "$ref": "#/$defs/RateLimitWindow",
            "default": {
              "enabled": true,
              "requests_per_minute": 0,
              "requests_per_hour": 0
            }
          },
          "ip_whitelist": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Ip Whitelist",
            "type": "array"
          },
          "blocked_message": {
            "default": "",
            "title": "Blocked Message",
            "type": "string",
            "x-widget": "textarea"
          },
          "blocked_message_en": {
            "default": "",
            "title": "Blocked Message En",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "RateLimitsBlock",
        "type": "object"
      },
      "SafetyLoggingBlock": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "log_all_turns": {
            "default": false,
            "title": "Log All Turns",
            "type": "boolean"
          },
          "retention_days": {
            "default": 30,
            "minimum": 0,
            "title": "Retention Days",
            "type": "integer"
          }
        },
        "title": "SafetyLoggingBlock",
        "type": "object"
      },
      "SafetyPreset": {
        "additionalProperties": true,
        "properties": {
          "moderation": {
            "default": "",
            "title": "Moderation",
            "type": "string",
            "x-choices": [
              "never",
              "smart",
              "always"
            ]
          },
          "legal_classifier": {
            "default": "",
            "title": "Legal Classifier",
            "type": "string",
            "x-choices": [
              "never",
              "smart",
              "always"
            ]
          },
          "prompt_injection": {
            "default": false,
            "title": "Prompt Injection",
            "type": "boolean"
          },
          "legal_trigger_override": {
            "default": false,
            "title": "Legal Trigger Override",
            "type": "boolean"
          },
          "threshold_multiplier": {
            "default": 1.0,
            "title": "Threshold Multiplier",
            "type": "number"
          },
          "double_check": {
            "default": false,
            "title": "Double Check",
            "type": "boolean"
          }
        },
        "title": "SafetyPreset",
        "type": "object"
      },
      "TurnLimitsBlock": {
        "additionalProperties": true,
        "description": "Die äußere HTTP-Grenze der Züge je IP (Paket 19, M-4 / Entscheid P19-E3) — für\n``/api/chat``, ``/api/chat/stream``, ``/api/agent`` und ``/api/agent/stream``, je Route\ngezählt. Leer heißt ``RATE_LIMIT_CHAT`` (``services/config_loader.load_turn_limits``).\n„Angemeldet“ gilt nur für eine vom MCP bestätigte Person oder einen Zug der Anlage.",
        "properties": {
          "anonymous": {
            "default": "",
            "title": "Anonymous",
            "type": "string"
          },
          "authenticated": {
            "default": "",
            "title": "Authenticated",
            "type": "string"
          }
        },
        "title": "TurnLimitsBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "security_level": {
        "default": "standard",
        "title": "Security Level",
        "type": "string"
      },
      "presets": {
        "additionalProperties": {
          "$ref": "#/$defs/SafetyPreset"
        },
        "default": {},
        "title": "Presets",
        "type": "object"
      },
      "extra_crisis_terms": {
        "default": [],
        "items": {
          "maxLength": 100,
          "type": "string"
        },
        "maxItems": 200,
        "title": "Extra Crisis Terms",
        "type": "array"
      },
      "extra_pii_terms": {
        "default": [],
        "items": {
          "maxLength": 100,
          "type": "string"
        },
        "maxItems": 200,
        "title": "Extra Pii Terms",
        "type": "array"
      },
      "crisis_blocked_tools": {
        "default": [],
        "items": {
          "type": "string",
          "x-catalog": "mcp_tools"
        },
        "title": "Crisis Blocked Tools",
        "type": "array"
      },
      "crisis_pattern": {
        "default": "",
        "title": "Crisis Pattern",
        "type": "string",
        "x-catalog": "patterns"
      },
      "threat_pattern": {
        "default": "",
        "title": "Threat Pattern",
        "type": "string",
        "x-catalog": "patterns"
      },
      "crisis_message": {
        "default": "Es tut mir leid, dass es dir gerade nicht gut geht. Bitte wende dich an deine Familie oder an die Ansprechperson in deiner Einrichtung — du musst das nicht allein tragen.",
        "title": "Crisis Message",
        "type": "string",
        "x-widget": "textarea"
      },
      "crisis_message_en": {
        "default": "I'm sorry you're going through a hard time. Please reach out to your family or to the contact person at your institution — you don't have to carry this alone.",
        "title": "Crisis Message En",
        "type": "string",
        "x-widget": "textarea"
      },
      "escalation": {
        "$ref": "#/$defs/EscalationBlock",
        "default": {
          "mode": "",
          "legal_classifier": true,
          "thresholds": {},
          "hard_block_categories": [],
          "downgrade_false_positives": true
        }
      },
      "rate_limits": {
        "$ref": "#/$defs/RateLimitsBlock",
        "default": {
          "enabled": false,
          "per_session": {
            "enabled": true,
            "requests_per_hour": 0,
            "requests_per_minute": 0
          },
          "per_ip": {
            "enabled": true,
            "requests_per_hour": 0,
            "requests_per_minute": 0
          },
          "ip_whitelist": [],
          "blocked_message": "",
          "blocked_message_en": ""
        }
      },
      "turn_limits": {
        "$ref": "#/$defs/TurnLimitsBlock",
        "default": {
          "anonymous": "",
          "authenticated": ""
        }
      },
      "logging": {
        "$ref": "#/$defs/SafetyLoggingBlock",
        "default": {
          "enabled": true,
          "log_all_turns": false,
          "retention_days": 30
        }
      }
    },
    "title": "SafetyConfigArea",
    "type": "object"
  },
  "04-signals/signal-modulations": {
    "$defs": {
      "SignalDef": {
        "additionalProperties": true,
        "properties": {
          "dimension": {
            "default": "",
            "title": "Dimension",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "tone": {
            "default": "",
            "title": "Tone",
            "type": "string"
          },
          "length": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Length"
          },
          "skip_intro": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Skip Intro"
          },
          "one_option": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "One Option"
          },
          "show_more": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Show More"
          },
          "add_sources": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Add Sources"
          },
          "show_overview": {
            "anyOf": [
              {
                "type": "boolean"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Show Overview"
          }
        },
        "title": "SignalDef",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "signals": {
        "additionalProperties": {
          "$ref": "#/$defs/SignalDef"
        },
        "default": {},
        "title": "Signals",
        "type": "object"
      },
      "reduce_items_signals": {
        "default": [],
        "items": {
          "type": "string"
        },
        "title": "Reduce Items Signals",
        "type": "array"
      }
    },
    "title": "SignalModulationsArea",
    "type": "object"
  },
  "04-states/states": {
    "$defs": {
      "StateDef": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "description": {
            "default": "",
            "title": "Description",
            "type": "string",
            "x-widget": "textarea"
          },
          "role": {
            "default": "",
            "title": "Role",
            "type": "string"
          },
          "bot_directive": {
            "default": "",
            "title": "Bot Directive",
            "type": "string",
            "x-widget": "textarea"
          },
          "next_likely": {
            "default": [],
            "items": {
              "type": "string",
              "x-catalog": "states"
            },
            "title": "Next Likely",
            "type": "array"
          },
          "selection_criteria": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Selection Criteria",
            "type": "array"
          }
        },
        "required": [
          "id"
        ],
        "title": "StateDef",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "states": {
        "default": [],
        "items": {
          "$ref": "#/$defs/StateDef"
        },
        "title": "States",
        "type": "array"
      }
    },
    "title": "StatesArea",
    "type": "object"
  },
  "01-base/tone-modifiers": {
    "$defs": {
      "ToneModifier": {
        "additionalProperties": true,
        "properties": {
          "tone": {
            "default": "locker",
            "title": "Tone",
            "type": "string"
          },
          "length_bias": {
            "default": 0.0,
            "maximum": 0.3,
            "minimum": -0.3,
            "title": "Length Bias",
            "type": "number",
            "x-step": 0.05,
            "x-thresholds": [
              -0.15,
              0.15
            ],
            "x-widget": "slider"
          },
          "formality": {
            "default": "wie_user",
            "title": "Formality",
            "type": "string"
          },
          "card_text_mode": {
            "default": "minimal",
            "title": "Card Text Mode",
            "type": "string"
          },
          "override": {
            "default": false,
            "title": "Override",
            "type": "boolean"
          }
        },
        "title": "ToneModifier",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "default_modifier": {
        "$ref": "#/$defs/ToneModifier",
        "default": {
          "tone": "locker",
          "length_bias": 0.0,
          "formality": "wie_user",
          "card_text_mode": "minimal",
          "override": false
        }
      }
    },
    "title": "ToneModifiersArea",
    "type": "object"
  },
  "01-base/upload-config": {
    "$defs": {
      "UploadSettings": {
        "additionalProperties": true,
        "description": "Was die Person hochladen darf und wie lange es bleibt.",
        "properties": {
          "dokument_im_chat": {
            "default": true,
            "title": "Dokument Im Chat",
            "type": "boolean"
          },
          "dokument_ohne_anmeldung": {
            "default": true,
            "title": "Dokument Ohne Anmeldung",
            "type": "boolean"
          },
          "ablage_in_wlo": {
            "default": true,
            "title": "Ablage In Wlo",
            "type": "boolean"
          },
          "max_mb": {
            "default": 10,
            "maximum": 25,
            "minimum": 1,
            "title": "Max Mb",
            "type": "integer"
          },
          "max_seiten": {
            "default": 300,
            "maximum": 1000,
            "minimum": 1,
            "title": "Max Seiten",
            "type": "integer"
          },
          "aufbewahrung_h": {
            "default": 24,
            "maximum": 72,
            "minimum": 1,
            "title": "Aufbewahrung H",
            "type": "integer"
          },
          "lokal_max_dateien": {
            "default": 10,
            "maximum": 30,
            "minimum": 1,
            "title": "Lokal Max Dateien",
            "type": "integer"
          },
          "lokal_max_mb_gesamt": {
            "default": 50,
            "maximum": 200,
            "minimum": 1,
            "title": "Lokal Max Mb Gesamt",
            "type": "integer"
          },
          "ocr": {
            "default": true,
            "title": "Ocr",
            "type": "boolean"
          },
          "ocr_max_seiten": {
            "default": 20,
            "maximum": 50,
            "minimum": 1,
            "title": "Ocr Max Seiten",
            "type": "integer"
          },
          "vorauswahl": {
            "default": "chat",
            "enum": [
              "auto",
              "wlo",
              "chat"
            ],
            "title": "Vorauswahl",
            "type": "string"
          }
        },
        "title": "UploadSettings",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "upload": {
        "$ref": "#/$defs/UploadSettings",
        "default": {
          "dokument_im_chat": true,
          "dokument_ohne_anmeldung": true,
          "ablage_in_wlo": true,
          "max_mb": 10,
          "max_seiten": 300,
          "aufbewahrung_h": 24,
          "lokal_max_dateien": 10,
          "lokal_max_mb_gesamt": 50,
          "ocr": true,
          "ocr_max_seiten": 20,
          "vorauswahl": "chat"
        }
      }
    },
    "title": "UploadConfigArea",
    "type": "object"
  },
  "01-base/website-tour": {
    "$defs": {
      "LabelPath": {
        "additionalProperties": true,
        "properties": {
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "label_en": {
            "default": "",
            "title": "Label En",
            "type": "string"
          },
          "path": {
            "default": "",
            "title": "Path",
            "type": "string"
          }
        },
        "title": "LabelPath",
        "type": "object"
      },
      "TourFlow": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "weg": {
            "default": "",
            "title": "Weg",
            "type": "string"
          },
          "bedeutung": {
            "default": "",
            "title": "Bedeutung",
            "type": "string"
          },
          "tour_einstieg": {
            "default": "",
            "title": "Tour Einstieg",
            "type": "string"
          }
        },
        "required": [
          "id"
        ],
        "title": "TourFlow",
        "type": "object"
      },
      "TourGroup": {
        "additionalProperties": true,
        "properties": {
          "id": {
            "title": "Id",
            "type": "string"
          },
          "label": {
            "default": "",
            "title": "Label",
            "type": "string"
          },
          "label_en": {
            "default": "",
            "title": "Label En",
            "type": "string"
          },
          "synonyms": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Synonyms",
            "type": "array"
          },
          "page": {
            "anyOf": [
              {
                "type": "string"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Page"
          },
          "angebote": {
            "anyOf": [
              {
                "items": {
                  "$ref": "#/$defs/LabelPath"
                },
                "type": "array"
              },
              {
                "type": "null"
              }
            ],
            "default": null,
            "title": "Angebote"
          }
        },
        "required": [
          "id"
        ],
        "title": "TourGroup",
        "type": "object"
      },
      "TourStepContact": {
        "additionalProperties": true,
        "properties": {
          "text": {
            "default": "",
            "title": "Text",
            "type": "string",
            "x-widget": "textarea"
          },
          "text_en": {
            "default": "",
            "title": "Text En",
            "type": "string",
            "x-widget": "textarea"
          },
          "links_label": {
            "default": "Hier geht's weiter",
            "title": "Links Label",
            "type": "string"
          },
          "links_label_en": {
            "default": "",
            "title": "Links Label En",
            "type": "string"
          }
        },
        "title": "TourStepContact",
        "type": "object"
      },
      "TourStepContent": {
        "additionalProperties": true,
        "properties": {
          "nav_label": {
            "default": "Zu den Bildungsinhalten",
            "title": "Nav Label",
            "type": "string"
          },
          "nav_label_en": {
            "default": "",
            "title": "Nav Label En",
            "type": "string"
          },
          "text": {
            "default": "",
            "title": "Text",
            "type": "string",
            "x-widget": "textarea"
          },
          "text_en": {
            "default": "",
            "title": "Text En",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "TourStepContent",
        "type": "object"
      },
      "TourStepGroup": {
        "additionalProperties": true,
        "properties": {
          "text": {
            "default": "",
            "title": "Text",
            "type": "string",
            "x-widget": "textarea"
          },
          "text_en": {
            "default": "",
            "title": "Text En",
            "type": "string",
            "x-widget": "textarea"
          },
          "unsure_label": {
            "default": "",
            "title": "Unsure Label",
            "type": "string"
          },
          "unsure_label_en": {
            "default": "",
            "title": "Unsure Label En",
            "type": "string"
          },
          "unsure_text": {
            "default": "",
            "title": "Unsure Text",
            "type": "string",
            "x-widget": "textarea"
          },
          "unsure_text_en": {
            "default": "",
            "title": "Unsure Text En",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "TourStepGroup",
        "type": "object"
      },
      "TourStepGroupPage": {
        "additionalProperties": true,
        "properties": {
          "nav_label": {
            "default": "Zur Seite",
            "title": "Nav Label",
            "type": "string"
          },
          "nav_label_en": {
            "default": "",
            "title": "Nav Label En",
            "type": "string"
          },
          "text": {
            "default": "",
            "title": "Text",
            "type": "string",
            "x-widget": "textarea"
          },
          "text_en": {
            "default": "",
            "title": "Text En",
            "type": "string",
            "x-widget": "textarea"
          }
        },
        "title": "TourStepGroupPage",
        "type": "object"
      },
      "TourStepIntro": {
        "additionalProperties": true,
        "properties": {
          "nav_label": {
            "default": "Zur Startseite",
            "title": "Nav Label",
            "type": "string"
          },
          "nav_label_en": {
            "default": "",
            "title": "Nav Label En",
            "type": "string"
          }
        },
        "title": "TourStepIntro",
        "type": "object"
      },
      "TourStepSolutions": {
        "additionalProperties": true,
        "properties": {
          "nav_label": {
            "default": "Weiter zum Abschluss",
            "title": "Nav Label",
            "type": "string"
          },
          "nav_label_en": {
            "default": "",
            "title": "Nav Label En",
            "type": "string"
          },
          "text": {
            "default": "",
            "title": "Text",
            "type": "string",
            "x-widget": "textarea"
          },
          "text_en": {
            "default": "",
            "title": "Text En",
            "type": "string",
            "x-widget": "textarea"
          },
          "angebote_label": {
            "default": "Für dich relevant",
            "title": "Angebote Label",
            "type": "string"
          },
          "angebote_label_en": {
            "default": "",
            "title": "Angebote Label En",
            "type": "string"
          },
          "sublinks_label": {
            "default": "Zum Stöbern",
            "title": "Sublinks Label",
            "type": "string"
          },
          "sublinks_label_en": {
            "default": "",
            "title": "Sublinks Label En",
            "type": "string"
          }
        },
        "title": "TourStepSolutions",
        "type": "object"
      },
      "TourSteps": {
        "additionalProperties": true,
        "description": "Paket 15 (D2): die sechs Schritte, in der Reihenfolge von ``domain/tour.STEP_ORDER``.\n\nBis dahin ``dict[str, Any]`` — ein JSON-Kasten. Die Vorgaben sind die Rückfälle, die\n``domain/tour`` beim Lesen einsetzt; gespeichert wird weiter das rohe Dokument.",
        "properties": {
          "intro": {
            "$ref": "#/$defs/TourStepIntro",
            "default": {
              "nav_label": "Zur Startseite",
              "nav_label_en": ""
            }
          },
          "group": {
            "$ref": "#/$defs/TourStepGroup",
            "default": {
              "text": "",
              "text_en": "",
              "unsure_label": "",
              "unsure_label_en": "",
              "unsure_text": "",
              "unsure_text_en": ""
            }
          },
          "group_page": {
            "$ref": "#/$defs/TourStepGroupPage",
            "default": {
              "nav_label": "Zur Seite",
              "nav_label_en": "",
              "text": "",
              "text_en": ""
            }
          },
          "content": {
            "$ref": "#/$defs/TourStepContent",
            "default": {
              "nav_label": "Zu den Bildungsinhalten",
              "nav_label_en": "",
              "text": "",
              "text_en": ""
            }
          },
          "solutions": {
            "$ref": "#/$defs/TourStepSolutions",
            "default": {
              "nav_label": "Weiter zum Abschluss",
              "nav_label_en": "",
              "text": "",
              "text_en": "",
              "angebote_label": "Für dich relevant",
              "angebote_label_en": "",
              "sublinks_label": "Zum Stöbern",
              "sublinks_label_en": ""
            }
          },
          "contact": {
            "$ref": "#/$defs/TourStepContact",
            "default": {
              "text": "",
              "text_en": "",
              "links_label": "Hier geht's weiter",
              "links_label_en": ""
            }
          }
        },
        "title": "TourSteps",
        "type": "object"
      },
      "WebsiteTourBlock": {
        "additionalProperties": true,
        "properties": {
          "enabled": {
            "default": true,
            "title": "Enabled",
            "type": "boolean"
          },
          "base_host": {
            "default": "",
            "title": "Base Host",
            "type": "string"
          },
          "home_path": {
            "default": "",
            "title": "Home Path",
            "type": "string"
          },
          "content_hub": {
            "default": "",
            "title": "Content Hub",
            "type": "string"
          },
          "contact_hub": {
            "default": "",
            "title": "Contact Hub",
            "type": "string"
          },
          "start_label": {
            "default": "",
            "title": "Start Label",
            "type": "string"
          },
          "trigger_phrases": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Trigger Phrases",
            "type": "array"
          },
          "flows": {
            "default": [],
            "items": {
              "$ref": "#/$defs/TourFlow"
            },
            "title": "Flows",
            "type": "array"
          },
          "intro": {
            "default": "",
            "title": "Intro",
            "type": "string",
            "x-widget": "textarea"
          },
          "intro_en": {
            "default": "",
            "title": "Intro En",
            "type": "string",
            "x-widget": "textarea"
          },
          "nudge": {
            "default": "",
            "title": "Nudge",
            "type": "string",
            "x-widget": "textarea"
          },
          "nudge_en": {
            "default": "",
            "title": "Nudge En",
            "type": "string",
            "x-widget": "textarea"
          },
          "explore": {
            "default": "",
            "title": "Explore",
            "type": "string",
            "x-widget": "textarea"
          },
          "explore_en": {
            "default": "",
            "title": "Explore En",
            "type": "string",
            "x-widget": "textarea"
          },
          "entry": {
            "additionalProperties": {
              "type": "string",
              "x-widget": "textarea"
            },
            "default": {},
            "title": "Entry",
            "type": "object"
          },
          "groups": {
            "default": [],
            "items": {
              "$ref": "#/$defs/TourGroup"
            },
            "title": "Groups",
            "type": "array"
          },
          "content_sublinks": {
            "default": [],
            "items": {
              "$ref": "#/$defs/LabelPath"
            },
            "title": "Content Sublinks",
            "type": "array"
          },
          "contact_links": {
            "default": [],
            "items": {
              "$ref": "#/$defs/LabelPath"
            },
            "title": "Contact Links",
            "type": "array"
          },
          "steps": {
            "$ref": "#/$defs/TourSteps",
            "default": {
              "intro": {
                "nav_label": "Zur Startseite",
                "nav_label_en": ""
              },
              "group": {
                "text": "",
                "text_en": "",
                "unsure_label": "",
                "unsure_label_en": "",
                "unsure_text": "",
                "unsure_text_en": ""
              },
              "group_page": {
                "nav_label": "Zur Seite",
                "nav_label_en": "",
                "text": "",
                "text_en": ""
              },
              "content": {
                "nav_label": "Zu den Bildungsinhalten",
                "nav_label_en": "",
                "text": "",
                "text_en": ""
              },
              "solutions": {
                "angebote_label": "Für dich relevant",
                "angebote_label_en": "",
                "nav_label": "Weiter zum Abschluss",
                "nav_label_en": "",
                "sublinks_label": "Zum Stöbern",
                "sublinks_label_en": "",
                "text": "",
                "text_en": ""
              },
              "contact": {
                "links_label": "Hier geht's weiter",
                "links_label_en": "",
                "text": "",
                "text_en": ""
              }
            }
          }
        },
        "title": "WebsiteTourBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "website_tour": {
        "$ref": "#/$defs/WebsiteTourBlock",
        "default": {
          "enabled": true,
          "base_host": "",
          "home_path": "",
          "content_hub": "",
          "contact_hub": "",
          "start_label": "",
          "trigger_phrases": [],
          "flows": [],
          "intro": "",
          "intro_en": "",
          "nudge": "",
          "nudge_en": "",
          "explore": "",
          "explore_en": "",
          "entry": {},
          "groups": [],
          "content_sublinks": [],
          "contact_links": [],
          "steps": {
            "contact": {
              "links_label": "Hier geht's weiter",
              "links_label_en": "",
              "text": "",
              "text_en": ""
            },
            "content": {
              "nav_label": "Zu den Bildungsinhalten",
              "nav_label_en": "",
              "text": "",
              "text_en": ""
            },
            "group": {
              "text": "",
              "text_en": "",
              "unsure_label": "",
              "unsure_label_en": "",
              "unsure_text": "",
              "unsure_text_en": ""
            },
            "group_page": {
              "nav_label": "Zur Seite",
              "nav_label_en": "",
              "text": "",
              "text_en": ""
            },
            "intro": {
              "nav_label": "Zur Startseite",
              "nav_label_en": ""
            },
            "solutions": {
              "angebote_label": "Für dich relevant",
              "angebote_label_en": "",
              "nav_label": "Weiter zum Abschluss",
              "nav_label_en": "",
              "sublinks_label": "Zum Stöbern",
              "sublinks_label_en": "",
              "text": "",
              "text_en": ""
            }
          }
        }
      }
    },
    "title": "WebsiteTourArea",
    "type": "object"
  },
  "01-base/welcome-config": {
    "$defs": {
      "WelcomeBlock": {
        "additionalProperties": true,
        "properties": {
          "greeting": {
            "default": "",
            "title": "Greeting",
            "type": "string",
            "x-primary": true,
            "x-widget": "textarea"
          },
          "quick_replies": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Quick Replies",
            "type": "array",
            "x-marker": "tour_reply",
            "x-primary": true
          },
          "tour_reply": {
            "default": "",
            "title": "Tour Reply",
            "type": "string"
          },
          "greeting_en": {
            "default": "",
            "title": "Greeting En",
            "type": "string",
            "x-primary": true,
            "x-widget": "textarea"
          },
          "quick_replies_en": {
            "default": [],
            "items": {
              "type": "string"
            },
            "title": "Quick Replies En",
            "type": "array",
            "x-marker": "tour_reply_en",
            "x-primary": true
          },
          "tour_reply_en": {
            "default": "",
            "title": "Tour Reply En",
            "type": "string"
          }
        },
        "title": "WelcomeBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "welcome": {
        "$ref": "#/$defs/WelcomeBlock",
        "default": {
          "greeting": "",
          "quick_replies": [],
          "tour_reply": "",
          "greeting_en": "",
          "quick_replies_en": [],
          "tour_reply_en": ""
        }
      }
    },
    "title": "WelcomeArea",
    "type": "object"
  },
  "01-base/widget-modes": {
    "$defs": {
      "WidgetModesBlock": {
        "additionalProperties": true,
        "properties": {
          "cards_inline_link_limit": {
            "default": 5,
            "maximum": 6,
            "minimum": 1,
            "title": "Cards Inline Link Limit",
            "type": "integer"
          },
          "cards_inline_link_title_max": {
            "default": 70,
            "maximum": 200,
            "minimum": 30,
            "title": "Cards Inline Link Title Max",
            "type": "integer"
          }
        },
        "title": "WidgetModesBlock",
        "type": "object"
      }
    },
    "additionalProperties": true,
    "properties": {
      "widget_modes": {
        "$ref": "#/$defs/WidgetModesBlock",
        "default": {
          "cards_inline_link_limit": 5,
          "cards_inline_link_title_max": 70
        }
      }
    },
    "title": "WidgetModesArea",
    "type": "object"
  }
} as const;


/** Every registered config area — the registry keys, nothing derived. */
export const AREA_KEYS: readonly string[] = [
  "01-base/base-persona",
  "01-base/card-pipeline",
  "01-base/classify-overrides",
  "01-base/context-actions",
  "01-base/device-config",
  "01-base/display-rules",
  "01-base/engine",
  "01-base/guardrails",
  "01-base/guide-mode",
  "01-base/header-nav",
  "01-base/kestra-flows",
  "01-base/placeholder-topics",
  "01-base/policy",
  "01-base/pricing",
  "01-base/privacy-config",
  "01-base/quality-log-config",
  "01-base/rag-retrieval",
  "01-base/safety-config",
  "01-base/tone-modifiers",
  "01-base/upload-config",
  "01-base/website-tour",
  "01-base/welcome-config",
  "01-base/widget-modes",
  "02-domain/domain-rules",
  "02-domain/guide-rules",
  "02-domain/wlo-plattform-wissen",
  "03-patterns",
  "04-entities/entities",
  "04-intents/intents",
  "04-personas",
  "04-signals/signal-modulations",
  "04-states/states",
  "05-canvas/material-types",
  "05-canvas/persona-priorities",
  "05-canvas/type-aliases",
  "05-knowledge/mcp-servers",
  "05-knowledge/rag-config",
  "06-ablaeufe",
  "eval/gold-flows"
] as const;
