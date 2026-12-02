import json
from pathlib import Path

from app.analyze import analyze_documents
from app.config import FIXTURE_PATH
from app.models import Document


def test_fixtures_produce_multiple_viewpoints():
    topics = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["topics"]
    assert len(topics) >= 3
    for topic in topics:
        docs = [Document(**item) for item in topic["documents"]]
        result = analyze_documents(topic["query"], docs, "demo", "test", [])
        assert len(result.viewpoints) >= 2, topic["id"]
        assert result.briefing
        assert result.learning_path
        assert result.stats["documents"] == len(docs)


if __name__ == "__main__":
    test_fixtures_produce_multiple_viewpoints()
    print("ok")
