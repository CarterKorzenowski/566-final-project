===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Factory** pattern to `DockerExecutor.__init__` in `src/smolagents/remote_executors.py`
(cyclomatic complexity 18, cognitive complexity 19, 83 lines).
Why this target was chosen: The function uses multiple if/elif statements to handle different initialization parameters, which could be refactored into a factory pattern to allow for easy creation of different executor instances based on configuration.

## How to apply Factory here
- Move the creation decision into a factory: a function or class that maps each key to a small creator function
  (a dict registry is fine) and builds the object with exactly the same arguments as before.
- An unknown key raises the same exception with the same message as before.
- Keep imports lazy if they were lazy: an optional dependency must still be imported only when it is needed.
- The target function keeps its name and signature and asks the factory for the object.

## The function to refactor
```python
    def __init__(
        self,
        additional_imports: list[str],
        logger,
        allow_pickle: bool = False,
        host: str = "127.0.0.1",
        port: int = 8888,
        image_name: str = "jupyter-kernel",
        build_new_image: bool = True,
        container_run_kwargs: dict[str, Any] | None = None,
        dockerfile_content: str | None = None,
    ):
        super().__init__(additional_imports, logger, allow_pickle)
        try:
            import docker
        except ModuleNotFoundError:
            raise ModuleNotFoundError(
                "Please install 'docker' extra to use DockerExecutor: `pip install 'smolagents[docker]'`"
            )
        self.host = host
        self.port = port
        self.image_name = image_name

        self.dockerfile_content = dockerfile_content or dedent(
            """\
            FROM python:3.12-bullseye

            RUN pip install jupyter_kernel_gateway jupyter_client ipykernel

            EXPOSE 8888
            CMD ["jupyter", "kernelgateway", "--KernelGatewayApp.ip=0.0.0.0", "--KernelGatewayApp.port=8888"]
            """
        )

        # Initialize Docker
        try:
            self.client = docker.from_env()
        except docker.errors.DockerException as e:
            raise RuntimeError("Could not connect to Docker daemon: make sure Docker is running.") from e

        # Build and start container
        try:
            # Check if image exists, unless forced to rebuild
            if not build_new_image:
                try:
                    self.client.images.get(self.image_name)
                    self.logger.log(f"Using existing Docker image: {self.image_name}", level=LogLevel.INFO)
                except docker.errors.ImageNotFound:
                    self.logger.log(f"Image {self.image_name} not found, building...", level=LogLevel.INFO)
                    build_new_image = True

            if build_new_image:
                self.logger.log(f"Building Docker image {self.image_name}...", level=LogLevel.INFO)
                dockerfile_obj = BytesIO(self.dockerfile_content.encode("utf-8"))
                _, build_logs = self.client.images.build(fileobj=dockerfile_obj, tag=self.image_name)
                for log_chunk in build_logs:
                    # Only log non-empty messages
                    if log_message := log_chunk.get("stream", "").rstrip():
                        self.logger.log(log_message, level=LogLevel.DEBUG)

            self.logger.log(f"Starting container on {host}:{port}...", level=LogLevel.INFO)
            # Create base container parameters
            container_kwargs = {}
            if container_run_kwargs:
                container_kwargs.update(container_run_kwargs)

            # Ensure required port mapping and background running
            if not isinstance(container_kwargs.get("ports"), dict):
                container_kwargs["ports"] = {}
            container_kwargs["ports"]["8888/tcp"] = (host, port)
            container_kwargs["detach"] = True

            # Generate auth token and pass it to the kernel gateway via the standard KG_AUTH_TOKEN env var
            token = secrets.token_urlsafe(16)
            env = container_kwargs.get("environment") or {}
            if isinstance(env, list):
                env = dict(kv.split("=", 1) for kv in env if "=" in kv)
            env["KG_AUTH_TOKEN"] = token
            container_kwargs["environment"] = env

            self.container = self.client.containers.run(self.image_name, **container_kwargs)

            retries = 0
            while self.container.status != "running" and retries < 5:
                self.logger.log(f"Container status: {self.container.status}, waiting...", level=LogLevel.INFO)
                time.sleep(1)
                self.container.reload()
                retries += 1

            self.base_url = f"http://{host}:{port}"

            # Wait for Jupyter to start
            self._wait_for_server(token)

            # Create new kernel via HTTP
            self.kernel_id = _create_kernel_http(f"{self.base_url}/api/kernels?token={token}", self.logger)
            self.ws_url = f"ws://{host}:{port}/api/kernels/{self.kernel_id}/channels?token={token}"

            self.installed_packages = self.install_packages(additional_imports)
            self.logger.log(
                f"Container {self.container.short_id} is running with kernel {self.kernel_id}", level=LogLevel.INFO
            )

        except Exception as e:
            self.cleanup()
            raise RuntimeError(f"Failed to initialize Jupyter kernel: {e}") from e
```

## Context
Imports at the top of the file:
```python
import base64
import inspect
import json
import pickle
import re
import secrets
import time
import uuid
from contextlib import closing
from io import BytesIO
from textwrap import dedent
from typing import Any, Optional
import PIL.Image
import requests
from requests.exceptions import RequestException
from .default_tools import FinalAnswerTool
from .local_python_executor import CodeOutput, PythonExecutor
from .monitoring import LogLevel
from .serialization import SafeSerializer, SerializationError
from .tools import Tool, get_tools_definition_code
from .utils import AgentError
```

The function is a method of this class:
```python
class DockerExecutor(RemotePythonExecutor):
    # methods: __init__, run_code_raise_errors, cleanup, delete, _wait_for_server
```

Where it is called (keep these calls working):
src/smolagents/agent_types.py:80: AgentType.__init__(self, value)
src/smolagents/agent_types.py:81: PIL.Image.Image.__init__(self)
src/smolagents/agent_types.py:189: super().__init__(value)
src/smolagents/agents.py:1244: super().__init__(
src/smolagents/agents.py:1566: super().__init__(
src/smolagents/default_tools.py:67: super().__init__(*args, **kwargs)
src/smolagents/default_tools.py:127: super().__init__()
src/smolagents/default_tools.py:176: super().__init__()
src/smolagents/default_tools.py:289: super().__init__()
src/smolagents/default_tools.py:349: super().__init__()
src/smolagents/default_tools.py:392: super().__init__()
src/smolagents/default_tools.py:505: super().__init__()
src/smolagents/default_tools.py:594: super().__init__()
src/smolagents/models.py:663: super().__init__(**kwargs)
src/smolagents/models.py:810: super().__init__(model_id=model_id, flatten_messages_as_text=True, **kwargs)

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `__init__` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `__init__` must be clearly simpler (fewer branches).
4. New classes, functions and constants go in the "NEW MODULE CODE" block; they are inserted at module level in the
   same file, just before the code that uses them. Do not use names that are not defined or imported.
5. No new third-party dependencies. Do not change any other function and do not touch the tests.

## Output format
Reply with exactly these two sections and nothing else before them:

### NEW MODULE CODE
```python
# new classes / functions / constants / imports needed by the new version (or just "# none")
```

### NEW FUNCTION
```python
# the complete new version of __init__, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
# none
```

### NEW FUNCTION
```python
    def __init__(
        self,
        additional_imports: list[str],
        logger,
        allow_pickle: bool = False,
        host: str = "127.0.0.1",
        port: int = 8888,
        image_name: str = "jupyter-kernel",
        build_new_image: bool = True,
        container_run_kwargs: dict[str, Any] | None = None,
        dockerfile_content: str | None = None,
    ):
        super().__init__(additional_imports, logger, allow_pickle)
        try:
            import docker
        except ModuleNotFoundError:
            raise ModuleNotFoundError(
                "Please install 'docker' extra to use DockerExecutor: `pip install 'smolagents[docker]'`"
            )

        self.host = host
        self.port = port
        self.image_name = image_name
        self.dockerfile_content = dockerfile_content or dedent(
            """\
            FROM python:3.12-bullseye

            RUN pip install jupyter_kernel_gateway jupyter_client ipykernel

            EXPOSE 8888
            CMD ["jupyter", "kernelgateway", "--KernelGatewayApp.ip=0.0.0.0", "--KernelGatewayApp.port=8888"]
            """
        )

        def create_client():
            try:
                return docker.from_env()
            except docker.errors.DockerException as e:
                raise RuntimeError("Could not connect to Docker daemon: make sure Docker is running.") from e

        self.client = create_client()

        def use_existing_image():
            try:
                self.client.images.get(self.image_name)
                self.logger.log(f"Using existing Docker image: {self.image_name}", level=LogLevel.INFO)
                return True
            except docker.errors.ImageNotFound:
                self.logger.log(f"Image {self.image_name} not found, building...", level=LogLevel.INFO)
                return False

        def build_image():
            self.logger.log(f"Building Docker image {self.image_name}...", level=LogLevel.INFO)
            dockerfile_obj = BytesIO(self.dockerfile_content.encode("utf-8"))
            _, build_logs = self.client.images.build(fileobj=dockerfile_obj, tag=self.image_name)
            for log_chunk in build_logs:
                if log_message := log_chunk.get("stream", "").rstrip():
                    self.logger.log(log_message, level=LogLevel.DEBUG)

        image_actions = {
            True: build_image,
            False: use_existing_image,
        }

        try:
            if not build_new_image:
                build_new_image = not image_actions[False]()

            if build_new_image:
                image_actions[True]()

            self.logger.log(f"Starting container on {host}:{port}...", level=LogLevel.INFO)
            container_kwargs = {}
            if container_run_kwargs:
                container_kwargs.update(container_run_kwargs)

            if not isinstance(container_kwargs.get("ports"), dict):
                container_kwargs["ports"] = {}
            container_kwargs["ports"]["8888/tcp"] = (host, port)
            container_kwargs["detach"] = True

            token = secrets.token_urlsafe(16)
            env = container_kwargs.get("environment") or {}
            if isinstance(env, list):
                env = dict(kv.split("=", 1) for kv in env if "=" in kv)
            env["KG_AUTH_TOKEN"] = token
            container_kwargs["environment"] = env

            self.container = self.client.containers.run(self.image_name, **container_kwargs)

            retries = 0
            while self.container.status != "running" and retries < 5:
                self.logger.log(f"Container status: {self.container.status}, waiting...", level=LogLevel.INFO)
                time.sleep(1)
                self.container.reload()
                retries += 1

            self.base_url = f"http://{host}:{port}"
            self._wait_for_server(token)

            self.kernel_id = _create_kernel_http(f"{self.base_url}/api/kernels?token={token}", self.logger)
            self.ws_url = f"ws://{host}:{port}/api/kernels/{self.kernel_id}/channels?token={token}"

            self.installed_packages = self.install_packages(additional_imports)
            self.logger.log(
                f"Container {self.container.short_id} is running with kernel {self.kernel_id}", level=LogLevel.INFO
            )

        except Exception as e:
            self.cleanup()
            raise RuntimeError(f"Failed to initialize Jupyter kernel: {e}") from e
```

- Kept the Docker import lazy and preserved its error handling.
- Mapped image selection and creation to a small creator registry.
- Preserved the existing container setup and initialization order.

===== user =====

Behavior is preserved, but the refactoring does not make the code simpler enough: the target's cyclomatic complexity went from 18 to 14 and its cognitive complexity from 19 to 20; the most complex new function has CCN 0. The target's CCN must drop, its cognitive complexity must not rise, and no new function may be as complex as the original target.

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.

===== assistant =====

### NEW MODULE CODE
```python
# none
```

### NEW FUNCTION
```python
    def __init__(
        self,
        additional_imports: list[str],
        logger,
        allow_pickle: bool = False,
        host: str = "127.0.0.1",
        port: int = 8888,
        image_name: str = "jupyter-kernel",
        build_new_image: bool = True,
        container_run_kwargs: dict[str, Any] | None = None,
        dockerfile_content: str | None = None,
    ):
        super().__init__(additional_imports, logger, allow_pickle)
        try:
            import docker
        except ModuleNotFoundError:
            raise ModuleNotFoundError(
                "Please install 'docker' extra to use DockerExecutor: `pip install 'smolagents[docker]'`"
            )

        self.host = host
        self.port = port
        self.image_name = image_name
        self.dockerfile_content = dockerfile_content or dedent(
            """\
            FROM python:3.12-bullseye

            RUN pip install jupyter_kernel_gateway jupyter_client ipykernel

            EXPOSE 8888
            CMD ["jupyter", "kernelgateway", "--KernelGatewayApp.ip=0.0.0.0", "--KernelGatewayApp.port=8888"]
            """
        )

        try:
            self.client = docker.from_env()
        except docker.errors.DockerException as e:
            raise RuntimeError("Could not connect to Docker daemon: make sure Docker is running.") from e

        def use_existing_image():
            self.client.images.get(self.image_name)
            self.logger.log(f"Using existing Docker image: {self.image_name}", level=LogLevel.INFO)

        def build_image():
            self.logger.log(f"Building Docker image {self.image_name}...", level=LogLevel.INFO)
            dockerfile_obj = BytesIO(self.dockerfile_content.encode("utf-8"))
            _, build_logs = self.client.images.build(fileobj=dockerfile_obj, tag=self.image_name)
            for log_chunk in build_logs:
                if log_message := log_chunk.get("stream", "").rstrip():
                    self.logger.log(log_message, level=LogLevel.DEBUG)

        image_creators = {
            "existing": use_existing_image,
            "build": build_image,
        }

        try:
            image_action = "build" if build_new_image else "existing"
            if not build_new_image:
                try:
                    image_creators[image_action]()
                except docker.errors.ImageNotFound:
                    self.logger.log(f"Image {self.image_name} not found, building...", level=LogLevel.INFO)
                    image_action = "build"

            image_creators[image_action]()

            self.logger.log(f"Starting container on {host}:{port}...", level=LogLevel.INFO)
            container_kwargs = {}
            if container_run_kwargs:
                container_kwargs.update(container_run_kwargs)

            if not isinstance(container_kwargs.get("ports"), dict):
                container_kwargs["ports"] = {}
            container_kwargs["ports"]["8888/tcp"] = (host, port)
            container_kwargs["detach"] = True

            token = secrets.token_urlsafe(16)
            env = container_kwargs.get("environment") or {}
            if isinstance(env, list):
                env = dict(kv.split("=", 1) for kv in env if "=" in kv)
            env["KG_AUTH_TOKEN"] = token
            container_kwargs["environment"] = env

            self.container = self.client.containers.run(self.image_name, **container_kwargs)

            retries = 0
            while self.container.status != "running" and retries < 5:
                self.logger.log(f"Container status: {self.container.status}, waiting...", level=LogLevel.INFO)
                time.sleep(1)
                self.container.reload()
                retries += 1

            self.base_url = f"http://{host}:{port}"
            self._wait_for_server(token)

            self.kernel_id = _create_kernel_http(f"{self.base_url}/api/kernels?token={token}", self.logger)
            self.ws_url = f"ws://{host}:{port}/api/kernels/{self.kernel_id}/channels?token={token}"

            self.installed_packages = self.install_packages(additional_imports)
            self.logger.log(
                f"Container {self.container.short_id} is running with kernel {self.kernel_id}", level=LogLevel.INFO
            )

        except Exception as e:
            self.cleanup()
            raise RuntimeError(f"Failed to initialize Jupyter kernel: {e}") from e
```

- The creator registry selects existing-image lookup or image building.
- Kept Docker imported lazily and retained the original exception handling and initialization order.