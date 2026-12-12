import os
import shutil
import socket
import time
from pathlib import Path
from random import randint
from subprocess import PIPE, Popen, TimeoutExpired

import pytest

from ru.hse.client.Client import Client


def _wait_for_server(log: Path, port: int) -> None:
    # Сервер пишет эту строку после регистрации HTTP-маршрутов.
    ready = f"Server is running on http://localhost:{port}"
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if ready in log.read_text(errors="replace"):
            return
        time.sleep(0.1)
    raise RuntimeError(
        f"Server did not start on port {port}\n{log.read_text(errors='replace')}"
    )


class TestServerClientSystem:
    @pytest.fixture(scope="module")
    def server_for_tests(self, tmp_path_factory):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield server_url
            return

        java = shutil.which("java")
        if java is None:
            raise RuntimeError("Java must be installed to run system tests")
        project_root = Path(__file__).resolve().parents[4]
        jar_path = project_root / "server" / "HomeTask04Java.jar"
        server_data = tmp_path_factory.mktemp("server")
        log = server_data / "server.log"

        host = "127.0.0.1"
        with socket.socket() as probe:
            probe.bind((host, 0))
            port = probe.getsockname()[1]

        with log.open("w") as output:
            process = Popen(
                [java, "-jar", str(jar_path), str(port)],
                cwd=server_data,
                stdin=PIPE,
                stdout=output,
                stderr=output,
                text=True,
            )
            try:
                _wait_for_server(log, port)
                yield f"http://{host}:{port}"
            finally:
                try:
                    process.communicate(input="stop\n", timeout=5)
                except TimeoutExpired:
                    process.kill()
                    process.communicate()

    @pytest.fixture(autouse=True)
    def client_for_tests(self, server_for_tests):
        self.client = Client(server_for_tests, None)

    def test_client_register_success(self):
        #arrange
        rand_value = randint(0, 2000)
        login = f"loginRegisterCorrect_{rand_value}"

        #act
        account = self.client.register(login, "somePassword")

        #assert
        assert account is not None
        assert account.active_session is not None

        self.client.logout(account)

    def test_client_login_success(self):
        #arrange
        rand_value = randint(0, 2000)
        login = f"loginCorrectForRelogin_{rand_value}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        #act
        account = self.client.login(login, "somePassword")

        #assert
        assert account is not None
        assert account.active_session

        self.client.logout(account)
