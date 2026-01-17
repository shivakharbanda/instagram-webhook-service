"""Instagram webhook payload examples for reference and testing."""

# Comments webhook payload
COMMENT_PAYLOAD_EXAMPLE = {
    "object": "instagram",
    "entry": [
        {
            "id": "17841400000000000",
            "time": 1704067200,
            "changes": [
                {
                    "field": "comments",
                    "value": {
                        "id": "17858897976611048",
                        "text": "This is a comment!",
                        "from": {"id": "17841400000000001", "username": "commenter_user"},
                        "media": {"id": "17895695668004550", "media_product_type": "FEED"},
                    },
                }
            ],
        }
    ],
}

# Messages webhook payload
MESSAGE_PAYLOAD_EXAMPLE = {
    "object": "instagram",
    "entry": [
        {
            "id": "17841400000000000",
            "time": 1704067200,
            "messaging": [
                {
                    "sender": {"id": "17841400000000001"},
                    "recipient": {"id": "17841400000000000"},
                    "timestamp": 1704067200000,
                    "message": {"mid": "m_1234567890", "text": "Hello!"},
                }
            ],
        }
    ],
}

# Mentions webhook payload
MENTION_PAYLOAD_EXAMPLE = {
    "object": "instagram",
    "entry": [
        {
            "id": "17841400000000000",
            "time": 1704067200,
            "changes": [
                {
                    "field": "mentions",
                    "value": {
                        "media_id": "17895695668004550",
                        "comment_id": "17858897976611048",
                    },
                }
            ],
        }
    ],
}

# Story insights webhook payload
STORY_INSIGHTS_PAYLOAD_EXAMPLE = {
    "object": "instagram",
    "entry": [
        {
            "id": "17841400000000000",
            "time": 1704067200,
            "changes": [
                {
                    "field": "story_insights",
                    "value": {
                        "media_id": "17895695668004550",
                        "exits": 10,
                        "replies": 5,
                        "reach": 1000,
                        "taps_forward": 50,
                        "taps_back": 20,
                        "impressions": 1200,
                    },
                }
            ],
        }
    ],
}
