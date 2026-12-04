[
  {
    "pattern": "Chain of Responsibility",
    "function": "evaluate_ast",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches through an ordered sequence of AST node type checks, so handlers can claim supported nodes while preserving first-match behavior."
  },
  {
    "pattern": "Chain of Responsibility",
    "function": "SafeSerializer.to_json_safe",
    "file": "src/smolagents/serialization.py",
    "reason": "It tries type-specific serialization cases in sequence, where the first matching type determines the conversion."
  },
  {
    "pattern": "Strategy",
    "function": "get_clean_message_list",
    "file": "src/smolagents/models.py",
    "reason": "Its image and text transformations vary with conversion settings, making those selectable behaviors candidates for separate strategies."
  },
  {
    "pattern": "Strategy",
    "function": "_parse_type_hint",
    "file": "src/smolagents/_function_type_hints_utils.py",
    "reason": "It selects a schema-conversion algorithm based on the type hint’s origin, a family of interchangeable conversion behaviors."
  },
  {
    "pattern": "Factory",
    "function": "SafeSerializer.from_json_safe",
    "file": "src/smolagents/serialization.py",
    "reason": "It selects the object to construct from the serialized type marker, so a marker-to-decoder factory can replace the conditional dispatch."
  },
  {
    "pattern": "Factory",
    "function": "DockerExecutor.__init__",
    "file": "src/smolagents/remote_executors.py",
    "reason": "It conditionally finds, builds, and configures a Docker image and container, which could be delegated to factories for the selected setup path."
  },
  {
    "pattern": "Command",
    "function": "evaluate_import",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches between import statement forms and executes a distinct operation for each, which can be represented by executable command handlers."
  },
  {
    "pattern": "Command",
    "function": "agglomerate_stream_deltas",
    "file": "src/smolagents/models.py",
    "reason": "It applies distinct updates for token usage, content, and tool-call deltas, which could be encapsulated as executable commands."
  }
]