import sys
import os

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import pytest
import pandas as pd
import tempfile
from pydantic import BaseModel, Field
from typing import Optional, Any, List, Dict
from unittest.mock import MagicMock, patch
from Load_CSV_to_SQL.src.Charge_csv_to_sql import sanitize_value, validate_and_collect, process_csv_with_schema

class MyTestSchema(BaseModel):
    id: int
    name: str
    valeur_test: Optional[float] = Field(default=None, alias="Value")

def test_sanitize_value():
    assert sanitize_value("  hello  ") == "hello"
    assert sanitize_value(float("nan")) is None
    assert sanitize_value("nan") is None
    assert sanitize_value("NaN") is None
    assert sanitize_value(10.0) == 10
    assert sanitize_value(10.5) == 10.5
    assert sanitize_value(None) is None

def test_validate_and_collect():
    schema = MyTestSchema
    records = [
        {"id": 1, "name": "test1", "valeur_test": 10.5},
        {"id": "invalid", "name": "test2"},
        {"id": 3, "name": "test3", "valeur_test": "NaN"},
        {"id": 4, "name": "test4", "Value": 20.0},
    ]
    valid, errors = validate_and_collect(records, schema)
    assert len(valid) == 3
    assert len(errors) == 1
    assert valid[0]["id"] == 1
    assert valid[1]["id"] == 3
    assert valid[1]["valeur_test"] is None
    assert valid[2]["id"] == 4
    assert valid[2]["valeur_test"] == 20.0
    assert "error_detail" in errors[0]

@patch("Load_CSV_to_SQL.src.Charge_csv_to_sql.engine")
def test_process_csv_with_schema(mock_engine):
    schema = MyTestSchema
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv') as tmp:
        tmp.write("id,name,Value\n1,test_a,10.5\n2,test_b,invalid\n")
        tmp_path = tmp.name
    try:
        process_csv_with_schema(tmp_path, "test.csv", "test_table", schema)
    except Exception as e:
        pytest.fail(f"process_csv_with_schema a levé une exception : {e}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
