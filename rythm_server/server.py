from mcp.server.fastmcp import FastMCP

mcp = FastMCP("rythm-server")


@mcp.tool()
def add(a: int, b: int) -> int:
    """دو عدد را با هم جمع می‌کند"""
    return a + b


if __name__ == "__main__":
    mcp.run()
