[
  {
    "pattern": "Chain of Responsibility",
    "function": "evaluate_call",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It tries several AST callable forms in sequence, with the first matching form determining how the function is resolved."
  },
  {
    "pattern": "Chain of Responsibility",
    "function": "get_clean_message_list",
    "file": "src/smolagents/models.py",
    "reason": "It processes different message content shapes and image handling cases in sequence, where the matching case determines how each element is converted."
  },
  {
    "pattern": "Strategy",
    "function": "CodeAgent._step_stream",
    "file": "src/smolagents/agents.py",
    "reason": "Its behavior switches between streaming and non-streaming model generation, making those interchangeable output strategies."
  },
  {
    "pattern": "Strategy",
    "function": "evaluate_augassign",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It selects an arithmetic algorithm based on the augmented assignment operator."
  },
  {
    "pattern": "Factory",
    "function": "tool",
    "file": "src/smolagents/tools.py",
    "reason": "It constructs and configures a Tool subclass from a function’s schema and signature."
  },
  {
    "pattern": "Factory",
    "function": "instance_to_source",
    "file": "src/smolagents/utils.py",
    "reason": "It chooses how to construct class source fragments based on the instance’s attributes, methods, and base class."
  },
  {
    "pattern": "Command",
    "function": "evaluate_class_def",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches class body statements by AST node type and performs a distinct operation for each."
  },
  {
    "pattern": "Command",
    "function": "evaluate_condition",
    "file": "src/smolagents/local_python_executor.py",
    "reason": "It dispatches comparison operators to different evaluation operations, each of which could be represented as an executable command."
  }
]