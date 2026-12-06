from src.ai.recommendation.recommendation_engine import recommend_offers


# Tool Definitions
RECOMMENDATION_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "recommend_offers",
            "description": (
                "Recommend telecom offers based on the user's "
                "budget, service type, minimum quota, and priorities. "
                "Use this tool when the user asks for offer recommendations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "budget": {
                        "type": ["number", "null"],
                        "description": "Maximum budget in Egyptian pounds."
                    },
                    "service_type": {
                        "type": "string",
                        "enum": [
                            "all",
                            "mobile_data",
                            "mobile_plans",
                            "fixed_home",
                            "home_wireless"
                        ]
                    },
                    "min_quota": {
                        "type": ["number", "null"],
                        "description": "Minimum internet quota in GB."
                    }
                },
                "required": [
                    "budget",
                    "service_type",
                    "min_quota"
                ]
            }
        }
    }
]


RAG_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_reviews",
            "description": (
                "Search telecom customer reviews and answer questions "
                "about customer experiences, complaints, sentiment, "
                "network quality, customer service, and comparisons."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "Question about telecom customer reviews."
                    }
                },
                "required": ["question"]
            }
        }
    }
]


# Lazy RAG Initialization
rag_pipeline = None


def get_rag_pipeline():
    global rag_pipeline

    if rag_pipeline is None:
        from src.ai.rag.rag_pipeline import RAGPipeline
        rag_pipeline = RAGPipeline()

    return rag_pipeline


# Tool Execution
def execute_tool(tool_name, arguments):

    if tool_name == "recommend_offers":

        budget = arguments.get("budget")
        min_quota = arguments.get("min_quota")

        if min_quota is None:
            min_quota = 0

        if budget is not None:
            budget = float(budget)

        min_quota = float(min_quota)

        preferences = {
            "budget": budget,
            "service_type": arguments.get("service_type", "all"),
            "min_quota": min_quota,
            "priorities": {
                "network": 3,
                "price": 3,
                "offers": 3,
                "service": 3,
                "app": 3
            },
            "nlp_text": ""
        }

        return recommend_offers(preferences)

    elif tool_name == "search_reviews":

        question = arguments.get("question", "")

        pipeline = get_rag_pipeline()

        return pipeline.ask(question)

    else:
        raise ValueError(f"Unknown tool: {tool_name}")