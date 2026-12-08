import hashlib
from urllib.parse import quote

from django.utils import timezone

MOCK_ISSUE_TEMPLATES = [
    (
        "build/CMakeLists.txt",
        "set(CMAKE_CXX_FLAGS \"${CMAKE_CXX_FLAGS} -O2 -Wno-error\")",
        "构建规范豁免规则 #01",
    ),
    (
        "build/scripts/compile.sh",
        "make -j$(nproc) IGNORE_WARNINGS=1",
        "构建规范豁免规则 #02",
    ),
    (
        "third_party/Makefile",
        "LDFLAGS += -Wl,-rpath,/usr/local/lib",
        "构建规范豁免规则 #03",
    ),
    (
        "src/module/BUILD.gn",
        "cflags_cc = [ \"-fno-stack-protector\" ]",
        "构建规范豁免规则 #04",
    ),
    (
        "packaging/spec/build.spec",
        "strip --strip-unneeded %{buildroot}/usr/lib64/*.so",
        "构建规范豁免规则 #05",
    ),
    (
        "cmake/toolchain.cmake",
        "add_definitions(-DDEBUG_BYPASS_CHECK=1)",
        "构建规范豁免规则 #06",
    ),
]


def get_summary(project_name: str, branch_name: str) -> dict:
    """Mock CodeCheck API: fetch latest build_check summary for a project & branch."""
    now = timezone.now()
    digest = hashlib.md5(f"{project_name}:{branch_name}".encode()).hexdigest()[:8]
    encoded_project = quote(project_name, safe="")
    encoded_branch = quote(branch_name, safe="")
    return {
        "project_name": project_name,
        "branch_name": branch_name,
        "start_time": now,
        "url": (
            f"https://codecheck.example.com/projects/{encoded_project}"
            f"/branches/{encoded_branch}/reports/{digest}-{now.strftime('%Y%m%d%H%M%S')}"
        ),
    }


def get_issues(project_name: str, branch_name: str) -> list[dict]:
    """Mock CodeCheck API: fetch build_check issue details for a project & branch."""
    seed = int(hashlib.md5(f"{project_name}:{branch_name}".encode()).hexdigest()[:8], 16)
    count = 3 + (seed % 4)  # 3 ~ 6 issues per scan
    issues = []
    for idx in range(count):
        file_path, src, rule_name = MOCK_ISSUE_TEMPLATES[(seed + idx) % len(MOCK_ISSUE_TEMPLATES)]
        issues.append(
            {
                "file_path": f"{project_name}/{file_path}",
                "src": src,
                "rule_name": rule_name,
            }
        )
    return issues
