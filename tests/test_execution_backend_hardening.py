"""Regression: sandbox escapes found by real-data testing (pandas reach-through, file writes)."""

import pytest

from execution_backend.validator import CodeValidationError, validate


@pytest.mark.parametrize("code", [
    "result = pd.io.common.os.getcwd()",
    "result = pd.io.common.sys.version",
    "df = pd.DataFrame({'a':[1]})\ndf.to_csv('x.csv')",
    "df = pd.DataFrame({'a':[1]})\ndf.to_csv(path_or_buf='x.csv')",
    "df = pd.DataFrame({'a':[1]})\ndf.to_json('x.json')",
    "df = pd.DataFrame({'a':[1]})\ndf.to_excel('x.xlsx')",
    "df = pd.DataFrame({'a':[1]})\ndf.to_parquet('x.parquet')",
    "result = pd.read_pickle('x.pkl')",
    "result = pd.eval('1+1')",
    "import numpy as np\nnp.save('x.npy', [1])",
    "import numpy as np\nresult = np.load('x.npy', allow_pickle=True)",
    "import matplotlib.pyplot as plt\nplt.plot([1])\nplt.savefig('x.png')",
])
def test_blocks_escape_and_write_primitives(code):
    with pytest.raises(CodeValidationError):
        validate(code)


@pytest.mark.parametrize("code", [
    "df = pd.DataFrame({'a':[1,2]})\nresult = df.to_json()",
    "df = pd.DataFrame({'a':[1,2]})\nresult = df.to_csv(index=False)",
    "df = pd.DataFrame({'a':[1,2]})\nresult = df.to_dict()",
    "df = pd.DataFrame({'a':[1,2]})\nresult = df.groupby('a').size().to_dict()",
    "result = pd.to_datetime('2024-01-01')",
    "import numpy as np\nresult = float(np.mean([1,2,3]))",
])
def test_still_allows_normal_analysis(code):
    validate(code)
