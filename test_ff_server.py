#!/usr/bin/env python3
"""
Test script for Yahoo Fantasy Football MCP Server
"""

import asyncio
from ff_mcp_server import TOOLS, TOOL_HANDLERS

async def test_server():
    """Test the MCP server functionality."""
    
    print("=== Yahoo Fantasy Football MCP Server Test ===")
    print(f"Available tools: {len(TOOLS)}")
    
    for tool in TOOLS:
        print(f"  - {tool.name}: {tool.description}")
    print()
    
    # Test data loading (this will fail without data files, but should show the structure)
    print("Testing data loading...")
    try:
        result = await TOOL_HANDLERS["load_historical_data"](years=[2022, 2023, 2024])
        print(f"Data loading result: {result[:200]}...")
    except Exception as e:
        print(f"Data loading test (expected to fail without data): {e}")
    print()
    
    # Test status
    print("Testing server status...")
    try:
        result = await TOOL_HANDLERS["status"]()
        print(f"Server status: {result}")
    except Exception as e:
        print(f"Status test failed: {e}")
    print()
    
    print("=== Server Structure Test Complete ===")
    print("Server is ready to run. Use:")
    print("  python ff_mcp_server.py")
    print("Or add to your MCP configuration.")

if __name__ == "__main__":
    asyncio.run(test_server())