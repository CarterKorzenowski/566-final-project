### NEW MODULE CODE
```python
def _initialize_docker_executor(executor, docker, additional_imports, host, port, image_name, build_new_image, container_run_kwargs):
    # Check if image exists, unless forced to rebuild
    if not build_new_image:
        try:
            executor.client.images.get(executor.image_name)
            executor.logger.log(f"Using existing Docker image: {executor.image_name}", level=LogLevel.INFO)
        except docker.errors.ImageNotFound:
            executor.logger.log(f"Image {executor.image_name} not found, building...", level=LogLevel.INFO)
            build_new_image = True

    if build_new_image:
        executor.logger.log(f"Building Docker image {executor.image_name}...", level=LogLevel.INFO)
        dockerfile_obj = BytesIO(executor.dockerfile_content.encode("utf-8"))
        _, build_logs = executor.client.images.build(fileobj=dockerfile_obj, tag=executor.image_name)
        for log_chunk in build_logs:
            if log_message := log_chunk.get("stream", "").rstrip():
                executor.logger.log(log_message, level=LogLevel.DEBUG)

    executor.logger.log(f"Starting container on {host}:{port}...", level=LogLevel.INFO)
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

    executor.container = executor.client.containers.run(executor.image_name, **container_kwargs)

    retries = 0
    while executor.container.status != "running" and retries < 5:
        executor.logger.log(f"Container status: {executor.container.status}, waiting...", level=LogLevel.INFO)
        time.sleep(1)
        executor.container.reload()
        retries += 1

    executor.base_url = f"http://{host}:{port}"
    executor._wait_for_server(token)
    executor.kernel_id = _create_kernel_http(f"{executor.base_url}/api/kernels?token={token}", executor.logger)
    executor.ws_url = f"ws://{host}:{port}/api/kernels/{executor.kernel_id}/channels?token={token}"
    executor.installed_packages = executor.install_packages(additional_imports)
    executor.logger.log(
        f"Container {executor.container.short_id} is running with kernel {executor.kernel_id}", level=LogLevel.INFO
    )


_DOCKER_EXECUTOR_SETUP_CREATORS = {
    "docker": _initialize_docker_executor,
}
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

    try:
        creator = _DOCKER_EXECUTOR_SETUP_CREATORS["docker"]
        creator(self, docker, additional_imports, host, port, image_name, build_new_image, container_run_kwargs)
    except Exception as e:
        self.cleanup()
        raise RuntimeError(f"Failed to initialize Jupyter kernel: {e}") from e
```

- Moved Docker image, container, and kernel setup into a module-level creator function.
- Kept the Docker import lazy and preserved the existing setup and error handling sequence.