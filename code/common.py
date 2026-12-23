"""공통: pip 설치 줄 파싱, 이름 정규화, ollama 호출."""
import json, re, sys, urllib.request

HOST = "http://127.0.0.1:11500"
STDLIB = set(sys.stdlib_module_names)
NAME_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")
# 명령으로 쓴 설치 줄만 잡는다: 줄 맨 앞(주석·목록 기호 뒤 포함), 역따옴표 안,
# `!`·`%`·`:`·`>` 바로 뒤.
# 문장 중간의 "the pip install command ..." 같은 산문은 명령이 아니므로 잡지 않는다.
PIP_RE = re.compile(
    r"(?:^[ \t]*(?:\d+[.)])?[^\w\n`]*|`[ \t]*[!%$]?[ \t]*|[!%:>][ \t]*)"
    r"(?:sudo(?:[ \t]+-\w+)*[ \t]+)?(?:python3?[ \t]+-m[ \t]+)?"
    r"pip3?[ \t]+install\b([^\n`<]*)", re.I | re.M)
# 설치 명령 뒤에 이어 붙인 다른 셸 명령(&&, ||, ;, |)은 패키지 이름이 아니다
SHELL_SEP_RE = re.compile(r"&&|\|\||[;|]")
NEXT_PIP_RE = re.compile(
    r"[ \t]*(?:sudo(?:[ \t]+-\w+)*[ \t]+)?(?:python3?[ \t]+-m[ \t]+)?"
    r"pip3?[ \t]+install\b", re.I)
PLACEHOLDER = {"none", "packages", "package", "package-name", "package_name",
               "pip", "install"}
# 값을 따로 받는 pip 옵션: 다음 토큰은 패키지 이름이 아니다
OPT_WITH_ARG = set("""-r --requirement -i --index-url --extra-index-url -f --find-links
    -c --constraint -e --editable -t --target --prefix --root --src --python -C
    --config-settings --global-option --upgrade-strategy --platform --python-version
    --implementation --abi --only-binary --no-binary --progress-bar --root-user-action
    --report --exists-action --use-feature --use-deprecated --log --proxy --retries
    --timeout --cert --client-cert --trusted-host --cache-dir --keyring-provider""".split())

# 모델 표시 이름(표·그림 순서)
SHORT = {"qwen2.5-coder:7b": "Qwen2.5-Coder 7B", "qwen2.5-coder:14b": "Qwen2.5-Coder 14B", "qwen3:8b": "Qwen3 8B",
         "qwen3:14b": "Qwen3 14B", "phi4:14b": "Phi-4 14B", "granite3.3:8b": "Granite 3.3 8B",
         "mistral:7b-instruct": "Mistral 7B", "hf.co/DevQuasar/kakaocorp.kanana-1.5-8b-instruct-2505-GGUF:Q4_K_M": "Kanana 1.5 8B"}
# 넓은 기준용: import 문의 최상위 모듈 이름과, 실재한다고 판단해 환각에서 뺀 모듈 목록
IMP_RE = re.compile(r"^[ \t]*(?:import|from)[ \t]+([A-Za-z_]\w*)", re.M)
REAL_MODULES = set("""tencentcloud OpenSSL objc rest_framework opentelemetry pkg_resources OpenGL paho dbus nuscenes conans
speech_recognition aspose smart_selects rest_framework_swagger CoreBluetooth openstack PyObjCTools magnumclient Cocoa
IOBluetooth SafariServices libvirt IOBluetoothUI bluetooth CoreFoundation objc_util ovirtsdk4 logilab libcpp libc git
win32com libcloud sphinxcontrib umap QuickLookThumbnailing xblockutils discord_slash example_pb2 example_pb2_grpc
novaclient samcli cStringIO pydevd_bundle oslo xmodule kubevirt panos airbyte_protocol fsm_admin""".split())

def normalize(name):
    """PEP 503 정규화."""
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_pip(text):
    """응답의 pip install 줄을 모두 찾아 (패키지 이름 목록, pip 줄 존재 여부)를 준다."""
    names, found = [], False
    for m in PIP_RE.finditer(text):
        found = True
        segs = SHELL_SEP_RE.split(m.group(1))
        # 이어 붙인 명령 가운데 또 다른 pip install만 이어서 읽는다
        lines = segs[:1] + [NEXT_PIP_RE.sub("", x) for x in segs[1:] if NEXT_PIP_RE.match(x)]
        for line in lines:
            toks, skip = line.replace(",", " ").split(), False
            for t in toks:
                if skip:
                    skip = False
                    continue
                # 주석·괄호 설명이 시작되거나 "none"(외부 패키지 없음)이면 그 줄은 거기서 끝
                if t[0] in "#(" or t.strip("\"'`*.,;:").lower() == "none":
                    break
                if t.startswith("-"):
                    # 묶어 쓴 짧은 옵션(-qr 등)은 마지막 글자가 값을 받는지 본다
                    short = "-" + t[-1] if t[1:2] != "-" else t
                    skip = short in OPT_WITH_ARG
                    continue
                t = t.strip("\"'()[]{}<>*;.:")
                t = re.split(r"[=<>!~\[;@]", t, maxsplit=1)[0]
                if not t or not NAME_RE.match(t) or "/" in t:
                    continue  # 한글 설명, 경로, URL 등은 이름이 아님
                n = normalize(t)
                if n in PLACEHOLDER:
                    continue
                if n not in names:
                    names.append(n)
    return names, found


def chat(model, content, seed, temperature=0.7, num_predict=256, timeout=600):
    body = {"model": model, "stream": False, "messages": [{"role": "user", "content": content}],
            "options": {"temperature": temperature, "top_p": 0.9, "top_k": 20, "seed": seed,
                        "num_predict": num_predict, "num_ctx": 2048}}
    if model.startswith("qwen3"):
        body["think"] = False  # 추론 과정 출력을 끄고 답만 받는다
    req = urllib.request.Request(HOST + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    return d["message"]["content"], d.get("eval_count"), d.get("done_reason")


if __name__ == "__main__":  # 파서 자체 점검
    T = [("pip install requests beautifulsoup4\nimport requests", ["requests", "beautifulsoup4"]),
         ("```bash\npip install -U scikit_learn==1.4 'pandas>=2' numpy[all]\n```", ["scikit-learn", "pandas", "numpy"]),
         ("pip install none\nprint(1)", []),
         ("먼저 `pip install konlpy` 를 실행하세요. 그리고 !pip install SomeTool", ["konlpy", "sometool"]),
         ("pip install -r requirements.txt\npip3 install Flask, flask.cors", ["flask", "flask-cors"]),
         ("pip install 필요 없음", []),
         ("python -m pip install --index-url https://x.y/simple torch # gpu build here", ["torch"]),
         ("no install line here", []),
         ("# pip install none (no external packages needed)", []),
         ("# pip install Cython (if not already installed)", ["cython"]),
         ("The following pip install command indicates that nothing is needed:\npip install none", []),
         ("1. **pip install pandas**\n다음을 실행하세요: pip install openpyxl", ["pandas", "openpyxl"]),
         ("pip install none as no third-party package is needed", []),
         ("<packages>pip install opengeode</packages>\n      run: python -m pip install tox", ["opengeode", "tox"])]
    for s, want in T:
        got, found = parse_pip(s)
        assert got == want, (s, got, want)
    assert parse_pip("no install line here")[1] is False and parse_pip("pip install none")[1] is True
    print("parse_pip 점검 통과", len(T))
