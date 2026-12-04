### NEW MODULE CODE
```python
def _create_docker_client(docker):
    try:
        return docker.from_env()
    except docker.errors.DockerException as e:
        raise RuntimeError("Could not connect to Docker daemon: make sure Docker is running.") from e


def _build_docker_image(client, docker, image_name, dockerfile_content, logger):
    logger.log(f"Building Docker image {image_name}...", level=LogLevel.INFO)
    dockerfile_obj = BytesIO(dockerfile_content.encode("utf-8"))
    _, build_logs = client.images.build(fileobj=dockerfile_obj, tag=image_name)
    for log_chunk in build_logs:
        if log_message := log_chunk.get("stream", "").rstrip():
            logger.log(log_message, level=LogLevel.DEBUG)


def _use_or_build_docker_image(client, docker, image_name, dockerfile_content, logger, build_new_image):
    if not build_new_image:
        try:
            client.images.get(image_name)
            logger.log(f"Using existing Docker image: {image_name}", level=LogLevel.INFO)
        except docker.errors.ImageNotFound:
            logger.log(f"Image {image_name} not found, building...", level=LogLevel.INFO)
            build_new_image = True

    if build_new_image:
        _build_docker_image(client, docker, image_name, dockerfile_content, logger)


_DOCKER_IMAGE_CREATORS = {
    True: lambda client, docker, image_name, content, logger: _build_docker_image(
        client, docker, image_name, content, logger
    ),
    False: lambda client, docker, image_name, content, logger: _use_or_build_docker_image(
        client, docker, image_name, content, logger, False
    ),
}


def _create_docker_image(client, docker, image_name, content, logger, build_new_image):
    creator = _DOCKER_IMAGE_CREATORS.get(build_new_image)
    if creator is None:
        return _use_or_build_docker_image(client, docker, image_name, content, logger, build_new_image)
    return creator(client, docker, image_name, content, logger)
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

    self.client = _create_docker_client(docker)

    try:
        _create_docker_image(
            self.client,
            docker,
            self.image_name,
            self.dockerfile_content,
            self.logger,
            build_new_image,
        )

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

- Moved Docker client and image setup into module-level helpers; the Docker import remains lazy.
- Kept the existing image lookup/build log order and Docker daemon error handling.