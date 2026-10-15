"""JSON schemas for LLM prompt outputs."""

from __future__ import annotations

from typing import Any, Dict

PLAYER_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "label"],
    "properties": {
        "id": {"type": "string"},
        "label": {"type": "string"},
        "role": {"type": ["string", "null"]},
    },
}

PAYOFF_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["player", "outcome", "value"],
    "properties": {
        "player": {"type": "string"},
        "outcome": {"type": "string"},
        "value": {"type": "number"},
        "unit": {"type": ["string", "null"]},
    },
}

GAME_CONTEXT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["raw_scenario", "players", "actions", "timing", "information", "confidence"],
    "properties": {
        "raw_scenario": {"type": "string"},
        "players": {
            "type": "array",
            "minItems": 2,
            "maxItems": 5,
            "items": PLAYER_SCHEMA,
        },
        "actions": {
            "type": "object",
            "additionalProperties": {
                "type": "array",
                "items": {"type": "string"},
            },
        },
        "payoffs": {
            "type": "array",
            "items": PAYOFF_SCHEMA,
        },
        "timing": {
            "type": "string",
            "enum": ["simultaneous", "sequential", "repeated"],
        },
        "information": {
            "type": "string",
            "enum": ["complete", "incomplete", "asymmetric"],
        },
        "outside_options": {
            "type": ["object", "null"],
            "additionalProperties": {"type": "number"},
        },
        "power_dynamics": {"type": ["string", "null"]},
        "constraints": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "ambiguities": {"type": "array", "items": {"type": "string"}},
        "payoff_components": {
            "type": ["array", "null"],
            "items": {
                "type": "object",
                "required": ["player", "amount"],
                "properties": {
                    "player": {"type": "string"},
                    "amount": {"type": "number"},
                    "when": {"type": "object", "additionalProperties": {"type": "string"}},
                    "label": {"type": "string"},
                },
            },
        },
        "group_payoff_rule": {
            "type": ["object", "null"],
            "required": ["counted_action"],
            "properties": {
                "counted_action": {"type": "string"},
                "amounts": {
                    "type": ["object", "null"],
                    "properties": {
                        "own_amount": {"type": "number"},
                        "per_count_amount": {"type": "number"},
                        "threshold": {"type": ["integer", "null"], "minimum": 0},
                        "threshold_amount": {"type": "number"},
                    },
                },
                "payoffs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["action", "total", "value"],
                        "properties": {
                            "action": {"type": "string"},
                            "total": {"type": "integer", "minimum": 0},
                            "value": {"type": "number"},
                        },
                    },
                },
            },
        },
        "price_negotiation": {
            "type": ["object", "null"],
            "required": ["buyer", "seller", "buyer_max", "seller_min"],
            "properties": {
                "buyer": {"type": "string"},
                "seller": {"type": "string"},
                "buyer_max": {"type": "number"},
                "seller_min": {"type": "number"},
            },
        },
        "signaling": {
            "type": ["object", "null"],
            "required": ["sender", "receiver", "types", "payoffs"],
            "properties": {
                "sender": {"type": "string"},
                "receiver": {"type": "string"},
                "types": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["name", "prior"],
                        "properties": {"name": {"type": "string"}, "prior": {"type": "number"}},
                    },
                },
                "payoffs": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["type", "message", "response", "sender", "receiver"],
                        "properties": {
                            "type": {"type": "string"},
                            "message": {"type": ["string", "null"]},
                            "response": {"type": "string"},
                            "sender": {"type": "number"},
                            "receiver": {"type": "number"},
                        },
                    },
                },
                "amounts": {
                    "type": ["object", "null"],
                    "properties": {
                        "worth": {"type": "object", "additionalProperties": {"type": "number"}},
                        "response_pay": {"type": "object", "additionalProperties": {"type": "number"}},
                        "by_type_response": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["type", "response", "sender", "receiver"],
                                "properties": {
                                    "type": {"type": "string"},
                                    "response": {"type": "string"},
                                    "sender": {"type": "number"},
                                    "receiver": {"type": "number"},
                                },
                            },
                        },
                        "message_cost": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["type", "message", "cost"],
                                "properties": {
                                    "type": {"type": "string"},
                                    "message": {"type": "string"},
                                    "cost": {"type": "number"},
                                },
                            },
                        },
                    },
                },
            },
        },
    },
}

CLASSIFICATION_OUTPUT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["selected_type", "confidence", "reasoning"],
    "properties": {
        "selected_type": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "reasoning": {"type": "string"},
    },
}

ASSUMPTIONS_OUTPUT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["critical_assumptions", "adjustable_parameters"],
    "properties": {
        "critical_assumptions": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["assumption", "impact", "if_wrong"],
                "properties": {
                    "assumption": {"type": "string"},
                    "impact": {"type": "string"},
                    "if_wrong": {"type": "string"},
                },
            },
        },
        "adjustable_parameters": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["parameter", "current_value", "reasonable_range", "sensitivity"],
                "properties": {
                    "parameter": {"type": "string"},
                    "current_value": {"type": "string"},
                    "reasonable_range": {"type": "string"},
                    "sensitivity": {"type": "string", "enum": ["high", "medium", "low"]},
                },
            },
        },
    },
}
