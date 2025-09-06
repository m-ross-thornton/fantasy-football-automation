#!/usr/bin/env python3
"""
Test Yahoo Fantasy API authentication standalone.
"""

import os
import sys
from pathlib import Path
import json

def test_oauth_file():
    """Test if OAuth file exists and is valid."""
    oauth_file = "oauth2.json"
    oauth_path = Path(oauth_file)
    
    print(f"Working directory: {os.getcwd()}")
    print(f"Looking for OAuth file: {oauth_path.absolute()}")
    print(f"OAuth file exists: {oauth_path.exists()}")
    
    if oauth_path.exists():
        try:
            with open(oauth_path) as f:
                oauth_data = json.load(f)
            
            print("✅ OAuth file is valid JSON")
            print(f"Has access_token: {'access_token' in oauth_data}")
            print(f"Has refresh_token: {'refresh_token' in oauth_data}")
            print(f"Has consumer_key: {'consumer_key' in oauth_data}")
            print(f"Token time: {oauth_data.get('token_time', 'Not found')}")
            
            return True
        except Exception as e:
            print(f"❌ Error reading OAuth file: {e}")
            return False
    else:
        print("❌ OAuth file not found")
        return False

def test_yahoo_api():
    """Test Yahoo Fantasy API connection."""
    try:
        from yahoo_oauth import OAuth2
        import yahoo_fantasy_api as yfa
        
        print("✅ Yahoo API modules imported successfully")
        
        # Test OAuth client creation
        oauth_client = OAuth2(None, None, from_file="oauth2.json")
        print("✅ OAuth2 client created")
        
        # Test game connection
        game = yfa.Game(oauth_client, 'nfl')
        print("✅ Game connection created")
        
        # Test getting leagues
        league_ids = game.league_ids(year=2025)
        print(f"✅ Found leagues: {league_ids}")
        
        if league_ids:
            league = game.to_league(league_ids[0])
            print(f"✅ Connected to league: {league_ids[0]}")
            
            # Test getting current week
            current_week = league.current_week()
            print(f"✅ Current week: {current_week}")
            
            # Test getting team
            team_key = league.team_key()
            team = league.to_team(team_key)
            print(f"✅ Connected to team: {team_key}")
            
            return True
        else:
            print("❌ No leagues found")
            return False
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Yahoo API error: {e}")
        print(f"Error type: {type(e).__name__}")
        return False

def main():
    """Run authentication tests."""
    print("=" * 50)
    print("Yahoo Fantasy API Authentication Test")
    print("=" * 50)
    
    # Test 1: OAuth file
    print("\n1. Testing OAuth file...")
    oauth_ok = test_oauth_file()
    
    # Test 2: Yahoo API
    print("\n2. Testing Yahoo API connection...")
    if oauth_ok:
        api_ok = test_yahoo_api()
    else:
        print("❌ Skipping API test due to OAuth file issues")
        api_ok = False
    
    # Summary
    print("\n" + "=" * 50)
    print("SUMMARY:")
    print(f"OAuth file: {'✅ OK' if oauth_ok else '❌ FAILED'}")
    print(f"Yahoo API: {'✅ OK' if api_ok else '❌ FAILED'}")
    
    if oauth_ok and api_ok:
        print("🎉 Authentication should work!")
        return True
    else:
        print("🚨 Authentication will fail!")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)