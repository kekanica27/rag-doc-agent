from langchain_core.tools import tool

@tool
def calculate_sum(a: float, b: float) -> float:
    """
    Calculate the sum of two numbers.
    Use this tool when a user ask to sum two numbers.
    """
    return a + b

@tool
def calculate_multiply(a: float, b: float) -> float:
    """
    Multiply exactly two independent numbers.

    Use for ordinary multiplication, not factorial calculations.
    """
    return a * b

@tool
def calculate_factorial(n: int) -> int:
    """
    Calculate the factorial of a single non-negative integer.

    Use this tool whenever the user asks for factorial,
    factorial notation (n!), or factorial calculations.

    Do not calculate factorial using calculate_multiply.
    """

    if n < 0:
        raise ValueError("Factorial is not defined for negative numbers.")

    if n > 100:
        raise ValueError("Maximum suppoerted factorial input is 100.")

    result = 1

    for number in range(2, n + 1):
        result *= number

    return result