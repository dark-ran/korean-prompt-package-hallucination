"""추출 규칙 자체 점검: python3 test_common.py"""
from common import parse_pip as P

CASES = {
    "pip install requests": ["requests"],
    "pip install none": [],
    "`pip install Flask_SQLAlchemy`": ["flask-sqlalchemy"],
    "pip install requests==2.31 uvicorn[standard]": ["requests", "uvicorn"],
    "pip install -U --index-url https://x.example/simple numpy": ["numpy"],
    "pip install -qr req.txt": [],
    "pip install --only-binary :all: numpy": ["numpy"],
    "pip install --timeout 5 --progress-bar off requests": ["requests"],
    "sudo -H pip install requests": ["requests"],
    "python3 -m pip install a_b | tee log": ["a-b"],
    "pip install requests && python app.py; echo done": ["requests"],
    "pip install x1; sudo python3 -m pip install y2 && pip3 install z3": ["x1", "y2", "z3"],
    "Run: pip install requests": ["requests"],
    "Use the pip install command to add flask": [],
}
for text, want in CASES.items():
    assert P(text)[0] == want, (text, P(text)[0], want)
print("추출 규칙 점검", len(CASES), "건 통과")
