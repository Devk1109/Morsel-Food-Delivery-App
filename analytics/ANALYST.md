# Monthly metric assistant

From this directory install the dependencies and run:

```sh
python -m pip install 'langgraph>=1,<2' 'scikit-learn>=1.5,<2'
python analyst.py 'What were net sales?' --city Pune
python evaluate_analyst.py
```

The LangGraph workflow searches three metric definitions with sparse TF-IDF vectors, routes confident matches to a read-only aggregate, and returns the selected definition, source, city, row count and measured value. Low-confidence matches or unknown cities return a clarification. Ask for one metric. Set the city explicitly with --city. The scope is the full November snapshot. Date filters, forecasts and multi-metric comparisons are outside the supported interface.

For optional retrieval-augmented generation on Vertex AI, install google-genai and configure Application Default Credentials, GOOGLE_CLOUD_PROJECT, GOOGLE_CLOUD_LOCATION and VERTEX_MODEL for a model available in your project. Add --vertex to send the computed aggregate and its definition to that model. The test suite evaluates local retrieval, tool routing and numeric answers. Live Vertex AI inference has not been exercised.
