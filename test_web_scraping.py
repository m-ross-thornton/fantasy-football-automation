#!/usr/bin/env python3
"""
Test script for web scraping integration in MCP server.
"""

import asyncio
import json
from fantasy_web_scraper import FantasyWebScraper

async def test_web_scraper():
    """Test the web scraper functionality."""
    scraper = FantasyWebScraper()
    
    print("Testing FantasyWebScraper...")
    
    # Test ESPN stats (this might not return real data due to scraping complexity)
    try:
        print("\n1. Testing ESPN player stats...")
        stats_df = scraper.get_espn_player_stats(week=1, season=2025)
        print(f"ESPN stats result: {len(stats_df)} players found")
        if not stats_df.empty:
            print(f"Sample: {stats_df.iloc[0].to_dict()}")
    except Exception as e:
        print(f"ESPN stats test failed: {str(e)}")
    
    # Test FantasyPros projections
    try:
        print("\n2. Testing FantasyPros projections...")
        projections_df = scraper.get_fantasypros_projections(week=1, scoring="PPR")
        print(f"FantasyPros projections result: {len(projections_df)} players found")
        if not projections_df.empty:
            print(f"Sample: {projections_df.iloc[0].to_dict()}")
    except Exception as e:
        print(f"FantasyPros projections test failed: {str(e)}")
    
    # Test player news
    try:
        print("\n3. Testing player news...")
        news = scraper.get_player_news(player_names=["Josh Allen"], limit=3)
        print(f"Player news result: {len(news) if news else 0} articles found")
        if news:
            print(f"Sample: {news[0]}")
    except Exception as e:
        print(f"Player news test failed: {str(e)}")
    
    # Test weekly matchups
    try:
        print("\n4. Testing weekly matchups...")
        matchups_df = scraper.get_weekly_matchups(week=1, season=2025)
        print(f"Weekly matchups result: {len(matchups_df)} games found")
        if not matchups_df.empty:
            print(f"Sample: {matchups_df.iloc[0].to_dict()}")
    except Exception as e:
        print(f"Weekly matchups test failed: {str(e)}")
    
    # Test injury report
    try:
        print("\n5. Testing injury report...")
        injuries_df = scraper.get_injury_report()
        print(f"Injury report result: {len(injuries_df)} players found")
        if not injuries_df.empty:
            print(f"Sample: {injuries_df.iloc[0].to_dict()}")
    except Exception as e:
        print(f"Injury report test failed: {str(e)}")
    
    print("\n✅ Web scraper integration test completed!")
    return True

if __name__ == "__main__":
    asyncio.run(test_web_scraper())