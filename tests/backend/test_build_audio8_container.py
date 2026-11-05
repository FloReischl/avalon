import os
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPT = Path("deploy/build_audio8_container.sh").resolve()


@pytest.fixture
def deployment_environment(tmp_path: Path) -> tuple[dict[str, str], Path]:
    home = tmp_path / "home"
    config_dir = home / ".avalon"
    config_dir.mkdir(parents=True)
    (config_dir / "config.yaml").write_text(
        """tts: # Text-to-speech providers
  kokoro:
    host: 127.0.0.1
    port: 9000
  audio8: # GPU provider
    host: 192.168.178.60 # Audio8 host
    port: 8000 # Audio8 port
""",
        encoding="utf-8",
    )

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "commands.log"
    (bin_dir / "docker").write_text(
        "#!/usr/bin/env bash\nprintf 'docker %s\\n' \"$*\" >> \"$COMMAND_LOG\"\n"
        "if [[ \"$1 $2 $3\" == \"container inspect avalon-audio8\" ]]; then exit 1; fi\n",
        encoding="utf-8",
    )
    (bin_dir / "curl").write_text(
        "#!/usr/bin/env bash\n"
        "printf 'curl %s\\n' \"$*\" >> \"$COMMAND_LOG\"\n"
        "url=${!#}\n"
        "output=\n"
        "while (( $# )); do\n"
        "  [[ $1 == --output ]] && { output=$2; shift 2; continue; }\n"
        "  shift\n"
        "done\n"
        "if [[ $url == */health ]]; then\n"
        "  IFS=, read -ra statuses <<< \"$HEALTH_STATUSES\"\n"
        "  index=$(cat \"$CURL_STATE\" 2>/dev/null || echo 0)\n"
        "  printf '%s' $((index + 1)) > \"$CURL_STATE\"\n"
        "  printf '%s' \"${statuses[index]}\"\n"
        "else\n"
        "  [[ -n $output && $output != /dev/null ]] && printf '%s' \"$SYNTHESIS_BODY\" > \"$output\"\n"
        "  printf '%s' \"$SYNTHESIS_STATUS\"\n"
        "fi\n",
        encoding="utf-8",
    )
    for command in (bin_dir / "docker", bin_dir / "curl"):
        command.chmod(0o755)

    environment = os.environ | {
        "HOME": str(home),
        "PATH": f"{bin_dir}:{Path(sys.executable).parent}:{os.environ['PATH']}",
        "COMMAND_LOG": str(log_file),
        "CURL_STATE": str(tmp_path / "curl-state"),
        "HEALTH_STATUSES": "200",
        "SYNTHESIS_STATUS": "200",
        "SYNTHESIS_BODY": "wav",
    }
    return environment, log_file


def run_deployment(environment: dict[str, str], tmp_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(SCRIPT)],
        cwd=tmp_path,
        env=environment,
        text=True,
        capture_output=True,
    )


def test_uses_audio8_yaml_values_with_inline_comments(
    deployment_environment: tuple[dict[str, str], Path], tmp_path: Path
) -> None:
    environment, log_file = deployment_environment

    result = run_deployment(environment, tmp_path)

    assert result.returncode == 0, result.stderr
    commands = log_file.read_text(encoding="utf-8")
    assert "--publish 192.168.178.60:8000:8000" in commands
    assert "http://192.168.178.60:8000/health" in commands
    assert "http://192.168.178.60:8000/synthesize" in commands
    assert "127.0.0.1:9000" not in commands


@pytest.mark.parametrize("health_statuses", ["302,200", "500,200"])
def test_retries_readiness_until_http_200(
    deployment_environment: tuple[dict[str, str], Path], tmp_path: Path, health_statuses: str
) -> None:
    environment, log_file = deployment_environment
    environment["HEALTH_STATUSES"] = health_statuses

    result = run_deployment(environment, tmp_path)

    assert result.returncode == 0, result.stderr
    assert log_file.read_text(encoding="utf-8").count("/health") == 2


@pytest.mark.parametrize(
    ("status", "body"),
    [("302", "wav"), ("500", "wav"), ("200", "")],
)
def test_requires_http_200_and_nonempty_synthesis_body(
    deployment_environment: tuple[dict[str, str], Path], tmp_path: Path, status: str, body: str
) -> None:
    environment, _ = deployment_environment
    environment["SYNTHESIS_STATUS"] = status
    environment["SYNTHESIS_BODY"] = body

    result = run_deployment(environment, tmp_path)

    assert result.returncode != 0
