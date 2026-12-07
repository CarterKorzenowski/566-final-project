"""A case that no test covers: a starred item inside a list, run by smolagents' Python interpreter."""
from smolagents.local_python_executor import BASE_PYTHON_TOOLS, evaluate_python_code

code = "a = [1, 2]\n[*a, 3]"
try:
    print("result:", evaluate_python_code(code, dict(BASE_PYTHON_TOOLS), state={})[0])
except Exception as e:
    print("ERROR:", str(e)[-60:])
