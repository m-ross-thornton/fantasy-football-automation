#!/usr/bin/env python3
"""
Yahoo Fantasy Football MCP Server - Streamlined Version

A streamlined MCP server with consolidated tools for Yahoo Fantasy Football management.
"""

import json
import logging
import shutil
import os
import sys
from typing import Any, Dict, List, Optional
import pandas as pd
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Context
import yahoo_fantasy_api as yfa
from yahoo_oauth import OAuth2
from contextlib import asynccontextmanager

from data_loader import FantasyDataLoader
from ml_predictor import FantasyPointsPredictor, LineupOptimizer
from fantasy_web_scraper import FantasyWebScraper

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Determine cache directory - use temp directory if project dir isn't writable
project_dir = Path(__file__).parent
cache_dir = project_dir / "data" / "cache"

# Try to create cache in project directory, fall back to temp directory if needed
try:
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = str(cache_dir)
except (OSError, PermissionError):
    # Fall back to temp directory
    import tempfile
    cache_path = os.path.join(tempfile.gettempdir(), "ff_scraper_cache")

# Global server state
server_state = {
    'oauth_client': None,
    'game': None, 
    'league': None,
    'team': None,
    'data_loader': FantasyDataLoader(),
    'predictor': FantasyPointsPredictor(),
    'optimizer': LineupOptimizer(),
    'web_scraper': FantasyWebScraper(cache_dir=cache_path),
    'historical_data': None,
    'game_points_df': None,
    'authenticated': False
}

def parse_params(params):
    """Safely parse parameters from various input formats."""
    if params is None:
        return {}
    elif isinstance(params, dict):
        return params
    elif isinstance(params, str):
        try:
            import json
            return json.loads(params) if params.strip() else {}
        except json.JSONDecodeError:
            return {}
    else:
        return {}

async def ensure_authentication():
    """Ensure Yahoo Fantasy API authentication is valid and refresh if needed."""
    try:
        # Try multiple OAuth file locations
        oauth_file_options = [
            "oauth2.json",  # Current directory
            str(project_dir / "oauth2.json"),  # Project directory
            "/Users/ross/Projects/ff_project/oauth2.json"  # Absolute path
        ]
        
        oauth_file = None
        for option in oauth_file_options:
            oauth_path = Path(option)
            if oauth_path.exists():
                oauth_file = str(oauth_path)
                print(f"🔑 Found OAuth file: {oauth_path.absolute()}", file=sys.stderr)
                break
        
        if not oauth_file:
            print(f"❌ OAuth file not found in any of these locations:", file=sys.stderr)
            for option in oauth_file_options:
                print(f"  - {Path(option).absolute()}", file=sys.stderr)
            logger.error(f"OAuth file not found in any location")
            return False
        
        # Initialize or refresh OAuth client
        if not server_state['oauth_client']:
            print("🔄 Initializing OAuth client...", file=sys.stderr)
            server_state['oauth_client'] = OAuth2(None, None, from_file=oauth_file)
            print("✅ OAuth client initialized", file=sys.stderr)
        
        # Initialize game connection
        if not server_state['game']:
            print("🏈 Connecting to Yahoo Fantasy API...", file=sys.stderr)
            server_state['game'] = yfa.Game(server_state['oauth_client'], 'nfl')
            print("✅ Yahoo Fantasy API connected", file=sys.stderr)
        
        # Get current league (this will test authentication)
        print("📋 Fetching league information...", file=sys.stderr)
        league_ids = server_state['game'].league_ids(year=2025)
        
        if league_ids:
            print(f"🏆 Found leagues: {league_ids}", file=sys.stderr)
            
            if not server_state['league'] or server_state['league'].league_id != league_ids[0]:
                print(f"🔗 Connecting to league: {league_ids[0]}", file=sys.stderr)
                server_state['league'] = server_state['game'].to_league(league_ids[0])
            
            # Get user's team
            if not server_state['team']:
                print("👥 Getting team information...", file=sys.stderr)
                team_key = server_state['league'].team_key()
                server_state['team'] = server_state['league'].to_team(team_key)
                print(f"✅ Connected to team: {team_key}", file=sys.stderr)
            
            server_state['authenticated'] = True
            print(f"🎉 Authentication successful! League: {league_ids[0]}", file=sys.stderr)
            logger.info(f"Authentication verified. Connected to league: {league_ids[0]}")
            return True
        else:
            print("⚠️ No leagues found for 2025 season", file=sys.stderr)
            server_state['authenticated'] = False
            logger.warning("No leagues found for 2025 season")
            return False
            
    except Exception as e:
        print(f"❌ Authentication failed: {str(e)}", file=sys.stderr)
        print(f"❌ Error type: {type(e).__name__}", file=sys.stderr)
        logger.error(f"Authentication failed: {str(e)}")
        server_state['authenticated'] = False
        # Reset state on authentication failure
        server_state['oauth_client'] = None
        server_state['game'] = None
        server_state['league'] = None
        server_state['team'] = None
        return False

# Lifespan management for server startup/shutdown
@asynccontextmanager
async def lifespan(app):
    """Manage server lifecycle."""
    # Startup: Try to authenticate (non-blocking)
    try:
        print("Starting Yahoo Fantasy Football MCP Server...", file=sys.stderr)
        print(f"Working directory: {os.getcwd()}", file=sys.stderr)
        print(f"Python path: {sys.path[0]}", file=sys.stderr)
        print(f"Project dir: {project_dir}", file=sys.stderr)
        print(f"Cache path: {cache_path}", file=sys.stderr)
        
        # List current directory contents
        print("Current directory contents:", file=sys.stderr)
        try:
            for item in Path(".").iterdir():
                print(f"  - {item}", file=sys.stderr)
        except Exception as e:
            print(f"  Could not list directory: {e}", file=sys.stderr)
        
        await ensure_authentication()
        print("Server startup complete.", file=sys.stderr)
    except Exception as e:
        print(f"Startup authentication failed: {str(e)}. Will retry on API calls.", file=sys.stderr)
    
    yield  # Server runs here
    
    # Shutdown: cleanup if needed
    logger.info("Server shutting down")

# Initialize FastMCP server
mcp = FastMCP("Yahoo Fantasy Football", lifespan=lifespan)

# STREAMLINED TOOLS

@mcp.tool()
async def status() -> dict:
    """Get comprehensive server status, capabilities, and authentication state."""
    try:
        # Try to get current authentication status
        auth_test = await ensure_authentication()
        
        status_info = {
            "server": "Yahoo Fantasy Football MCP Server (Streamlined)",
            "version": "2.0.0",
            "working_directory": os.getcwd(),
            "project_directory": str(project_dir),
            "authentication_test": auth_test,
            "authenticated": server_state['authenticated'],
            "capabilities": {
                "yahoo_api": server_state['oauth_client'] is not None,
                "league_connected": server_state['league'] is not None,
                "team_connected": server_state['team'] is not None,
                "historical_data": server_state['game_points_df'] is not None,
                "ml_model_trained": server_state['predictor'].is_trained if server_state['predictor'] else False,
                "web_scraping": True
            }
        }
        
        # Check OAuth file accessibility
        oauth_file_options = [
            "oauth2.json",
            str(project_dir / "oauth2.json"),
            "/Users/ross/Projects/ff_project/oauth2.json"
        ]
        
        oauth_status = {}
        for option in oauth_file_options:
            oauth_path = Path(option)
            oauth_status[option] = {
                "exists": oauth_path.exists(),
                "absolute_path": str(oauth_path.absolute())
            }
        
        status_info["oauth_file_check"] = oauth_status
        
        if server_state['league']:
            try:
                status_info["current_week"] = server_state['league'].current_week()
                status_info["league_id"] = server_state['league'].league_id
            except Exception as e:
                status_info["league_error"] = str(e)
                
        return status_info
        
    except Exception as e:
        return {"error": f"Error getting status: {str(e)}"}

@mcp.tool()
async def league_management(action: str, params: dict = None) -> dict:
    """
    Comprehensive league management tool.
    
    Actions:
    - 'info': Get league information, settings, and current week
    - 'standings': Get current league standings and team records
    - 'teams': Get all teams in the league
    - 'settings': Get detailed league settings and rules
    """
    if not await ensure_authentication():
        return {"error": "Failed to authenticate with Yahoo Fantasy API."}
    
    # Handle parameters safely
    params = parse_params(params)
    
    try:
        if action == "info":
            positions = server_state['league'].positions()
            stat_categories = server_state['league'].stat_categories()
            current_week = server_state['league'].current_week()
            
            return {
                "action": "info",
                "current_week": current_week,
                "positions": positions,
                "scoring_categories": [cat["display_name"] for cat in stat_categories]
            }
            
        elif action == "standings":
            standings = server_state['league'].standings()
            standings_info = []
            
            for team in standings:
                team_info = {
                    "team_name": team.get("name", "Unknown"),
                    "manager": team.get("managers", [{}])[0].get("nickname", "Unknown"),
                    "wins": team.get("team_standings", {}).get("wins", 0),
                    "losses": team.get("team_standings", {}).get("losses", 0),
                    "ties": team.get("team_standings", {}).get("ties", 0),
                    "win_percentage": team.get("team_standings", {}).get("percentage", 0),
                    "points_for": team.get("team_standings", {}).get("points_for", 0),
                    "points_against": team.get("team_standings", {}).get("points_against", 0),
                    "rank": team.get("team_standings", {}).get("rank", 0),
                    "team_id": team.get("team_id")
                }
                standings_info.append(team_info)
                
            return {
                "action": "standings",
                "standings": standings_info,
                "total_teams": len(standings_info)
            }
            
        elif action == "teams":
            teams_dict = server_state['league'].teams()
            teams_info = []
            
            for team_key, team_data in teams_dict.items():
                team_info = {
                    "team_name": team_data.get("name", "Unknown"),
                    "manager": team_data.get("managers", [{}])[0].get("manager", {}).get("nickname", "Unknown") if team_data.get("managers") else "Unknown",
                    "team_id": team_data.get("team_id", "Unknown"),
                    "team_key": team_key,
                    "draft_grade": team_data.get("draft_grade", "N/A"),
                    "waiver_priority": team_data.get("waiver_priority", "Unknown")
                }
                teams_info.append(team_info)
                
            return {
                "action": "teams",
                "teams": teams_info,
                "total_teams": len(teams_info)
            }
            
        elif action == "settings":
            settings = server_state['league'].settings()
            positions = server_state['league'].positions()
            stat_categories = server_state['league'].stat_categories()
            
            return {
                "action": "settings",
                "league_name": settings.get("name", "Unknown"),
                "scoring_type": settings.get("scoring_type", "Unknown"),
                "roster_positions": positions,
                "stat_categories": [cat.get("display_name", "Unknown") for cat in stat_categories],
                "num_teams": settings.get("num_teams", 0),
                "season": settings.get("season", "Unknown"),
                "start_week": settings.get("start_week", 1),
                "end_week": settings.get("end_week", 17),
                "playoff_start_week": settings.get("playoff_start_week", 15)
            }
            
        else:
            return {"error": f"Unknown action '{action}'. Available: info, standings, teams, settings"}
            
    except Exception as e:
        return {"error": f"Error in league_management({action}): {str(e)}"}

@mcp.tool()
async def team_management(action: str, params: dict = None) -> dict:
    """
    Comprehensive team management tool.
    
    Actions:
    - 'roster': Get team roster (optional: team_id, week)
    - 'lineup': Set starting lineup (week, lineup)
    - 'matchup': Get weekly matchup info (optional: week)
    - 'transactions': Add/drop players (add_player_id, drop_player_id)
    - 'waiver_claim': Submit waiver claim (add_player_id, optional: drop_player_id, faab)
    - 'add_player': Add a single player (player_id)
    - 'drop_player': Drop a single player (player_id)
    """
    if not await ensure_authentication():
        return {"error": "Failed to authenticate with Yahoo Fantasy API."}
    
    # Handle parameters safely
    params = parse_params(params)
    
    try:
        if action == "roster":
            team_id = params.get("team_id")
            week = params.get("week")
            
            if team_id:
                team = server_state['league'].to_team(team_id)
            else:
                team = server_state['team']
                
            if not team:
                return {"error": "Team not found"}
                
            if week:
                roster = team.roster(week)
            else:
                roster = team.roster()
                
            roster_info = []
            for player in roster:
                # Handle different possible name formats from API
                name = player.get("name", "Unknown")
                if isinstance(name, dict):
                    name = name.get("full", "Unknown")
                
                # Handle position data
                positions = player.get("eligible_positions", [])
                if positions:
                    primary_position = positions[0] if isinstance(positions, list) else str(positions)
                else:
                    primary_position = player.get("primary_position", "Unknown")
                
                # Handle selected position
                selected_pos = player.get("selected_position", "BN")
                if isinstance(selected_pos, dict):
                    selected_pos = selected_pos.get("position", "BN")
                
                player_info = {
                    "name": name,
                    "position": primary_position,
                    "selected_position": selected_pos,
                    "status": player.get("status", "Active"),
                    "player_id": player.get("player_id", "Unknown")
                }
                roster_info.append(player_info)
                
            return {
                "action": "roster",
                "roster": roster_info,
                "team_id": team_id if team_id else "my_team",
                "week": week,
                "total_players": len(roster_info)
            }
            
        elif action == "lineup":
            week = params.get("week")
            lineup = params.get("lineup")
            
            if not week or not lineup:
                return {"error": "Week and lineup parameters required"}
                
            modified_lineup = []
            for player in lineup:
                modified_lineup.append({
                    'player_id': int(player['player_id']),
                    'selected_position': player['position']
                })
                
            result = server_state['team'].change_positions(week, modified_lineup)
            return {
                "action": "lineup",
                "status": "success",
                "message": f"Lineup set successfully for week {week}",
                "week": week
            }
            
        elif action == "matchup":
            week = params.get("week")
            
            if week is None:
                week = server_state['league'].current_week()
                
            matchup = server_state['team'].matchup(week)
            
            if not matchup:
                return {"error": f"No matchup found for week {week}"}
                
            matchup_info = {
                "action": "matchup",
                "week": week,
                "my_team": {
                    "name": matchup.get("teams", [{}])[0].get("name", "Unknown"),
                    "manager": matchup.get("teams", [{}])[0].get("managers", [{}])[0].get("nickname", "Unknown"),
                    "projected_points": matchup.get("teams", [{}])[0].get("team_projected_points", {}).get("total", 0),
                    "actual_points": matchup.get("teams", [{}])[0].get("team_points", {}).get("total", 0)
                },
                "opponent": {
                    "name": matchup.get("teams", [{}])[1].get("name", "Unknown") if len(matchup.get("teams", [])) > 1 else "Unknown",
                    "manager": matchup.get("teams", [{}])[1].get("managers", [{}])[0].get("nickname", "Unknown") if len(matchup.get("teams", [])) > 1 else "Unknown",
                    "projected_points": matchup.get("teams", [{}])[1].get("team_projected_points", {}).get("total", 0) if len(matchup.get("teams", [])) > 1 else 0,
                    "actual_points": matchup.get("teams", [{}])[1].get("team_points", {}).get("total", 0) if len(matchup.get("teams", [])) > 1 else 0
                }
            }
            
            return matchup_info
            
        elif action == "transactions":
            add_player_id = params.get("add_player_id")
            drop_player_id = params.get("drop_player_id")
            
            if not add_player_id or not drop_player_id:
                return {"error": "add_player_id and drop_player_id required"}
            
            try:
                # Convert to integers as required by the API
                add_player_id = int(add_player_id)
                drop_player_id = int(drop_player_id)
                
                # Use the correct API method for add and drop
                result = server_state['team'].add_and_drop_players(add_player_id, drop_player_id)
                
                return {
                    "action": "transactions",
                    "status": "success",
                    "message": f"Successfully added player {add_player_id} and dropped player {drop_player_id}",
                    "transaction_result": result,
                    "add_player_id": add_player_id,
                    "drop_player_id": drop_player_id
                }
                
            except ValueError as ve:
                return {"error": f"Invalid player ID format. Must be integers: {str(ve)}"}
            except Exception as e:
                return {
                    "action": "transactions",
                    "status": "error", 
                    "message": f"Transaction failed: {str(e)}",
                    "error_type": type(e).__name__,
                    "add_player_id": add_player_id,
                    "drop_player_id": drop_player_id
                }
            
        elif action == "waiver_claim":
            add_player_id = params.get("add_player_id")
            drop_player_id = params.get("drop_player_id")
            faab = params.get("faab")  # Free Agent Acquisition Budget bid
            
            if not add_player_id:
                return {"error": "add_player_id required"}
            
            try:
                # Convert to integers as required by the API
                add_player_id = int(add_player_id)
                if drop_player_id:
                    drop_player_id = int(drop_player_id)
                if faab is not None:
                    faab = int(faab)
                
                # Use appropriate waiver claim method based on parameters
                if drop_player_id:
                    # Claim player and drop another
                    result = server_state['team'].claim_and_drop_players(add_player_id, drop_player_id, faab=faab)
                    message = f"Waiver claim submitted for player {add_player_id}, dropping {drop_player_id}"
                else:
                    # Just claim player (roster spot must be available)
                    result = server_state['team'].claim_player(add_player_id, faab=faab)
                    message = f"Waiver claim submitted for player {add_player_id}"
                
                response = {
                    "action": "waiver_claim",
                    "status": "success",
                    "message": message,
                    "add_player_id": add_player_id,
                    "transaction_result": result
                }
                
                if drop_player_id:
                    response["drop_player_id"] = drop_player_id
                if faab is not None:
                    response["faab_bid"] = faab
                    
                return response
                
            except ValueError as ve:
                return {"error": f"Invalid parameter format. Player IDs and FAAB must be integers: {str(ve)}"}
            except Exception as e:
                return {
                    "action": "waiver_claim",
                    "status": "error",
                    "message": f"Waiver claim failed: {str(e)}",
                    "error_type": type(e).__name__,
                    "add_player_id": add_player_id,
                    "drop_player_id": drop_player_id if drop_player_id else None,
                    "faab_bid": faab if faab is not None else None
                }
                
        elif action == "add_player":
            player_id = params.get("player_id")
            
            if not player_id:
                return {"error": "player_id required"}
            
            try:
                # Convert to integer as required by the API
                player_id = int(player_id)
                
                result = server_state['team'].add_player(player_id)
                
                return {
                    "action": "add_player",
                    "status": "success",
                    "message": f"Successfully added player {player_id}",
                    "player_id": player_id,
                    "transaction_result": result
                }
                
            except ValueError as ve:
                return {"error": f"Invalid player ID format. Must be integer: {str(ve)}"}
            except Exception as e:
                return {
                    "action": "add_player",
                    "status": "error",
                    "message": f"Add player failed: {str(e)}",
                    "error_type": type(e).__name__,
                    "player_id": player_id
                }
                
        elif action == "drop_player":
            player_id = params.get("player_id")
            
            if not player_id:
                return {"error": "player_id required"}
            
            try:
                # Convert to integer as required by the API
                player_id = int(player_id)
                
                result = server_state['team'].drop_player(player_id)
                
                return {
                    "action": "drop_player",
                    "status": "success",
                    "message": f"Successfully dropped player {player_id}",
                    "player_id": player_id,
                    "transaction_result": result
                }
                
            except ValueError as ve:
                return {"error": f"Invalid player ID format. Must be integer: {str(ve)}"}
            except Exception as e:
                return {
                    "action": "drop_player",
                    "status": "error",
                    "message": f"Drop player failed: {str(e)}",
                    "error_type": type(e).__name__,
                    "player_id": player_id
                }
            
        else:
            return {"error": f"Unknown action '{action}'. Available: roster, lineup, matchup, transactions, waiver_claim, add_player, drop_player"}
            
    except Exception as e:
        return {"error": f"Error in team_management({action}): {str(e)}"}

@mcp.tool()
async def player_research(action: str, params: dict = None) -> dict:
    """
    Comprehensive player research and analysis tool.
    
    Actions:
    - 'available': Get available players (optional: position, limit)
    - 'stats': Get player stats (player_id, optional: week)
    - 'trending': Get trending players (optional: trend_type, limit)
    - 'news': Get player news (optional: player_names, limit)
    - 'injury_report': Get current injury report
    - 'analysis': Comprehensive player analysis (player_name, optional: week, season)
    """
    # Handle parameters safely
    params = parse_params(params)
    
    try:
        if action == "available":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            position = params.get("position", "ALL")
            limit = params.get("limit", 50)
            
            # Get free agents and waiver players
            free_agents = server_state['league'].free_agents('BN')[:limit//2]
            waiver_players = server_state['league'].waivers()[:limit//2]
            
            all_players = free_agents + waiver_players
            
            if position != "ALL":
                all_players = [p for p in all_players if position in p.get("eligible_positions", [])]
            
            player_info = []
            for player in all_players[:limit]:
                # Handle different possible name formats from API
                name = player.get("name", "Unknown")
                if isinstance(name, dict):
                    name = name.get("full", "Unknown")
                
                # Handle position data
                positions = player.get("eligible_positions", [])
                if positions:
                    primary_position = positions[0] if isinstance(positions, list) else str(positions)
                else:
                    primary_position = player.get("primary_position", "Unknown")
                
                # Handle ownership percentage - could be nested
                ownership = player.get("percent_owned", 0)
                if isinstance(ownership, dict):
                    ownership = ownership.get("value", 0)
                
                player_info.append({
                    "name": name,
                    "position": primary_position,
                    "player_id": player.get("player_id", "Unknown"),
                    "ownership_percent": ownership,
                    "status": player.get("status", "Active")
                })
                
            return {
                "action": "available",
                "position": position,
                "available_players": player_info,
                "total_found": len(player_info)
            }
            
        elif action == "stats":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            player_id = params.get("player_id")
            week = params.get("week")
            
            if not player_id:
                return {"error": "player_id required"}
                
            player = server_state['league'].player_details(player_id)
            
            if not player:
                return {"error": f"Player with ID {player_id} not found"}
                
            player_info = {
                "action": "stats",
                "name": player.get("name", {}).get("full", "Unknown"),
                "position": player.get("primary_position", "Unknown"),
                "team": player.get("editorial_team_abbr", "Unknown"),
                "status": player.get("status", "Active"),
                "injury_status": player.get("status_full", "Healthy"),
                "player_id": player.get("player_id"),
                "ownership_percent": player.get("percent_owned", {}).get("value", 0) if player.get("percent_owned") else 0
            }
            
            # Get stats if available
            if week:
                try:
                    stats = server_state['league'].player_stats([player_id], week)
                    if stats and len(stats) > 0:
                        player_info["weekly_stats"] = stats[0].get("player_stats", {}).get("stats", [])
                except:
                    pass  # Stats may not be available
                    
            return player_info
            
        elif action == "trending":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            trend_type = params.get("trend_type", "add")
            limit = params.get("limit", 25)
            
            # Get free agents as a proxy for trending - this is a simplified version
            if trend_type == "add":
                players = server_state['league'].free_agents("ALL")[:limit]
            else:
                players = server_state['league'].waivers()[:limit]
                
            trending_info = []
            for player in players:
                player_info = {
                    "name": player.get("name", {}).get("full", "Unknown"),
                    "position": player.get("primary_position", "Unknown"),
                    "team": player.get("editorial_team_abbr", "Unknown"),
                    "ownership_percent": player.get("percent_owned", {}).get("value", 0),
                    "player_id": player.get("player_id"),
                    "trend_type": trend_type
                }
                trending_info.append(player_info)
                
            return {
                "action": "trending",
                "trending_players": trending_info,
                "trend_type": trend_type,
                "total_found": len(trending_info)
            }
            
        elif action == "news":
            player_names = params.get("player_names")
            limit = params.get("limit", 20)
            
            news_data = server_state['web_scraper'].get_player_news(player_names, limit)
            
            if not news_data:
                return {"error": "No news found or failed to scrape data"}
                
            return {
                "action": "news",
                "player_names": player_names if player_names else "All players",
                "news": news_data,
                "total_articles": len(news_data),
                "sources": ["ESPN", "NFL.com", "FantasyPros"]
            }
            
        elif action == "injury_report":
            injury_df = server_state['web_scraper'].get_injury_report()
            
            if injury_df.empty:
                return {"error": "No injury data found or failed to scrape data"}
                
            injury_data = injury_df.to_dict('records')
                
            return {
                "action": "injury_report",
                "injury_report": injury_data,
                "total_injured": len(injury_data),
                "source": "NFL.com",
                "last_updated": "Real-time"
            }
            
        elif action == "analysis":
            player_name = params.get("player_name")
            week = params.get("week")
            season = params.get("season", 2025)
            
            if not player_name:
                return {"error": "player_name required"}
                
            if week is None:
                try:
                    if await ensure_authentication():
                        week = server_state['league'].current_week()
                    else:
                        week = 1
                except:
                    week = 1
                    
            # Get data from multiple sources
            stats_df = server_state['web_scraper'].get_espn_player_stats(week, season)
            projections_df = server_state['web_scraper'].get_fantasypros_projections(week)
            news = server_state['web_scraper'].get_player_news([player_name], 5)
            
            # Filter for specific player
            player_stats = stats_df[stats_df['name'].str.contains(player_name, case=False, na=False)] if not stats_df.empty else pd.DataFrame()
            player_projections = projections_df[projections_df['name'].str.contains(player_name, case=False, na=False)] if not projections_df.empty else pd.DataFrame()
            
            analysis = {
                "action": "analysis",
                "player_name": player_name,
                "week": week,
                "season": season,
                "current_stats": player_stats.to_dict('records')[0] if not player_stats.empty else None,
                "weekly_projection": player_projections.to_dict('records')[0] if not player_projections.empty else None,
                "recent_news": news[:3] if news else [],
                "analysis_complete": True,
                "sources": ["ESPN", "FantasyPros", "NFL.com"]
            }
            
            # Add summary recommendation
            if not player_stats.empty and not player_projections.empty:
                analysis["recommendation"] = "Data available from multiple sources - good for lineup decisions"
            elif not player_stats.empty or not player_projections.empty:
                analysis["recommendation"] = "Limited data available - use with caution"
            else:
                analysis["recommendation"] = "Insufficient data found - consider alternative players"
                
            return analysis
            
        else:
            return {"error": f"Unknown action '{action}'. Available: available, stats, trending, news, injury_report, analysis"}
            
    except Exception as e:
        return {"error": f"Error in player_research({action}): {str(e)}"}

@mcp.tool()
async def data_analytics(action: str, params: dict = None) -> dict:
    """
    Machine learning and data analytics tool.
    
    Actions:
    - 'load_data': Load historical data (optional: years)
    - 'predict': Get ML predictions (optional: week, position, top_n)
    - 'optimize': Generate optimal lineup (optional: week)
    - 'projections': Get current projections from web (optional: week, scoring)
    - 'matchups': Get weekly NFL matchups (optional: week, season)
    """
    # Handle parameters safely
    params = parse_params(params)
    
    try:
        if action == "load_data":
            years = params.get("years", [2023, 2024])
            
            # Load all historical data
            pbp_df, games_df, player_df, draft_df = server_state['data_loader'].load_all_data(years)
            
            # Create game points dataframe with features
            server_state['game_points_df'] = server_state['data_loader'].create_game_points_dataframe(player_df, games_df)
            server_state['game_points_df'] = server_state['data_loader'].add_advanced_features(server_state['game_points_df'], pbp_df)
            
            # Train the ML model
            training_results = server_state['predictor'].train(server_state['game_points_df'], train_seasons=years[:-1] if len(years) > 1 else years)
            
            # Store historical data
            server_state['historical_data'] = {
                'pbp_df': pbp_df,
                'games_df': games_df,
                'player_df': player_df,
                'draft_df': draft_df
            }
            
            return {
                "action": "load_data",
                "status": "success",
                "years_loaded": years,
                "total_players": len(player_df),
                "total_games": len(pbp_df) if not pbp_df.empty else 0,
                "model_trained": server_state['predictor'].is_trained,
                "training_results": training_results
            }
            
        elif action == "predict":
            if server_state['game_points_df'] is None:
                return {"error": "Historical data not loaded. Use 'load_data' action first."}
                
            if not server_state['predictor'].is_trained:
                return {"error": "Model not trained. Use 'load_data' action first."}
            
            week = params.get("week", 1)
            position = params.get("position", "ALL")
            top_n = params.get("top_n", 20)
            
            # Make predictions
            predictions_df = server_state['predictor'].predict(server_state['game_points_df'], season=2025, week=week)
            
            # Filter by position and get top N
            top_predictions = server_state['predictor'].get_top_players(predictions_df, position, top_n)
            
            # Format results
            results = []
            for _, player in top_predictions.iterrows():
                results.append({
                    "name": player['player_name'],
                    "position": player['position'], 
                    "team": player['team'],
                    "opponent": player['opponent'],
                    "predicted_points": round(player['predicted_points'], 2),
                    "prediction_lower": round(player['prediction_lower'], 2),
                    "prediction_upper": round(player['prediction_upper'], 2)
                })
                
            return {
                "action": "predict",
                "week": week,
                "position": position,
                "predictions": results,
                "total_players": len(results)
            }
            
        elif action == "optimize":
            if server_state['game_points_df'] is None or not server_state['predictor'].is_trained:
                return {"error": "Historical data and trained model required. Use 'load_data' action first."}
            
            week = params.get("week", 1)
            
            # Get predictions for the week
            predictions_df = server_state['predictor'].predict(server_state['game_points_df'], season=2025, week=week)
            
            # Get owned players if possible (try authentication but don't fail if it doesn't work)
            owned_players = None
            try:
                if await ensure_authentication():
                    roster = server_state['team'].roster()
                    owned_players = [p.get("name", {}).get("full") for p in roster if p.get("name", {}).get("full")]
            except:
                pass  # Use all players if can't get roster
            
            # Optimize lineup
            optimization_result = server_state['optimizer'].optimize_lineup(predictions_df, owned_players)
            optimization_result["action"] = "optimize"
            
            return optimization_result
            
        elif action == "projections":
            week = params.get("week")
            scoring = params.get("scoring", "PPR")
            
            if week is None:
                try:
                    if await ensure_authentication():
                        week = server_state['league'].current_week()
                    else:
                        week = 1
                except:
                    week = 1
                    
            projections_df = server_state['web_scraper'].get_fantasypros_projections(week, scoring)
            
            if projections_df.empty:
                return {"error": "No projections found or failed to scrape data"}
            
            projections = projections_df.head(25).to_dict('records')
                
            return {
                "action": "projections",
                "week": week,
                "scoring": scoring,
                "projections": projections,
                "total_players": len(projections),
                "source": "FantasyPros"
            }
            
        elif action == "matchups":
            week = params.get("week")
            season = params.get("season", 2025)
            
            if week is None:
                try:
                    if await ensure_authentication():
                        week = server_state['league'].current_week()
                    else:
                        week = 1
                except:
                    week = 1
                    
            matchups_df = server_state['web_scraper'].get_weekly_matchups(week, season)
            
            if matchups_df.empty:
                return {"error": "No matchup data found or failed to scrape data"}
                
            matchups = matchups_df.to_dict('records')
                
            return {
                "action": "matchups",
                "week": week,
                "season": season,
                "matchups": matchups,
                "total_games": len(matchups),
                "source": "ESPN/NFL.com"
            }
            
        else:
            return {"error": f"Unknown action '{action}'. Available: load_data, predict, optimize, projections, matchups"}
            
    except Exception as e:
        return {"error": f"Error in data_analytics({action}): {str(e)}"}

@mcp.tool()
async def strategy_advisor(action: str, params: dict = None) -> dict:
    """
    Strategic analysis and recommendation tool.
    
    Actions:
    - 'weekly_analysis': Comprehensive weekly analysis (optional: week)
    - 'season_strategy': Season-long strategic recommendations
    - 'opponent_analysis': Analyze opponent weaknesses (opponent_team_id, optional: week)
    - 'waiver_recommendations': Get waiver wire recommendations
    """
    # Handle parameters safely
    params = parse_params(params)
    
    try:
        if action == "weekly_analysis":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            week = params.get("week")
            
            if week is None:
                week = server_state['league'].current_week()
                
            # Get current roster
            roster = server_state['team'].roster(week)
            
            # Get matchup info
            matchup = server_state['team'].matchup(week)
            
            # Get available players
            free_agents = server_state['league'].free_agents("ALL")[:50]
            
            analysis = {
                "action": "weekly_analysis",
                "week": week,
                "current_roster_size": len(roster),
                "available_free_agents": len(free_agents),
                "matchup_info": {
                    "opponent": matchup.get("teams", [{}])[1].get("name", "Unknown") if matchup and len(matchup.get("teams", [])) > 1 else "No matchup",
                    "my_projected": matchup.get("teams", [{}])[0].get("team_projected_points", {}).get("total", 0) if matchup else 0,
                    "opponent_projected": matchup.get("teams", [{}])[1].get("team_projected_points", {}).get("total", 0) if matchup and len(matchup.get("teams", [])) > 1 else 0
                },
                "recommendations": [
                    "Use data_analytics with optimize action to get ML-optimized lineup",
                    "Use data_analytics with predict action to see individual player projections",
                    "Use player_research with available action for potential pickups",
                    "Use player_research with analysis action for detailed player analysis"
                ]
            }
            
            # Add ML predictions if available
            if server_state['predictor'].is_trained and server_state['game_points_df'] is not None:
                try:
                    predictions_df = server_state['predictor'].predict(server_state['game_points_df'], season=2025, week=week)
                    analysis["ml_predictions_available"] = True
                    analysis["total_predicted_players"] = len(predictions_df) if predictions_df is not None else 0
                except:
                    analysis["ml_predictions_available"] = False
            else:
                analysis["ml_predictions_available"] = False
                
            return analysis
            
        elif action == "season_strategy":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            current_week = server_state['league'].current_week()
            league_settings = server_state['league'].settings()
            
            # Get league standings for context
            standings = server_state['league'].standings()
            my_team_name = server_state['team'].name()
            
            my_standing = None
            for team in standings:
                if team.get("name") == my_team_name:
                    my_standing = team
                    break
                    
            strategy = {
                "action": "season_strategy",
                "current_week": current_week,
                "season_phase": "Regular Season" if current_week < league_settings.get("playoff_start_week", 15) else "Playoffs",
                "weeks_remaining": league_settings.get("end_week", 17) - current_week,
                "playoff_weeks_remaining": max(0, league_settings.get("end_week", 17) - league_settings.get("playoff_start_week", 15) + 1) if current_week < league_settings.get("playoff_start_week", 15) else 0,
                "team_record": f"{my_standing.get('team_standings', {}).get('wins', 0)}-{my_standing.get('team_standings', {}).get('losses', 0)}" if my_standing else "Unknown",
                "current_rank": my_standing.get('team_standings', {}).get('rank', 0) if my_standing else 0,
                "recommendations": []
            }
            
            # Strategic recommendations based on team position and time of season
            if current_week < 8:  # Early season
                strategy["recommendations"].extend([
                    "Focus on weekly lineup optimization",
                    "Monitor waiver wire for breakout players",
                    "Consider trading depth for upgrades at key positions"
                ])
            elif current_week < league_settings.get("playoff_start_week", 15):  # Mid-late season
                strategy["recommendations"].extend([
                    "Prepare for playoff schedule - check player matchups",
                    "Consider trading for playoff-schedule friendly players",
                    "Start hoarding defense/special teams with good playoff matchups"
                ])
            else:  # Playoffs
                strategy["recommendations"].extend([
                    "Focus on highest ceiling players",
                    "Avoid risky plays unless necessary",
                    "Check for any last-minute injury updates"
                ])
                
            return strategy
            
        elif action == "opponent_analysis":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            opponent_team_id = params.get("opponent_team_id")
            week = params.get("week")
            
            if not opponent_team_id:
                return {"error": "opponent_team_id required"}
                
            if week is None:
                week = server_state['league'].current_week()
                
            opponent_team = server_state['league'].to_team(opponent_team_id)
            opponent_roster = opponent_team.roster(week)
            
            position_strength = {}
            total_projected = 0
            
            for player in opponent_roster:
                pos = player.get("selected_position", {}).get("position", "BN")
                if pos not in ["BN", "IR"]:
                    # This would ideally get projected points, but we'll use a simplified version
                    position_strength[pos] = position_strength.get(pos, 0) + 1
                    
            analysis = {
                "action": "opponent_analysis",
                "opponent_team_id": opponent_team_id,
                "week": week,
                "position_breakdown": position_strength,
                "roster_size": len(opponent_roster),
                "analysis": "Opponent roster analysis complete",
                "recommendation": "Focus on picking up players at positions where opponent is weak"
            }
            
            return analysis
            
        elif action == "waiver_recommendations":
            if not await ensure_authentication():
                return {"error": "Failed to authenticate with Yahoo Fantasy API."}
                
            # This is a simplified version - could be enhanced with more complex logic
            standings = server_state['league'].standings()
            
            waiver_order = []
            for i, team in enumerate(reversed(standings), 1):  # Reverse order for waiver priority
                waiver_info = {
                    "waiver_position": i,
                    "team_name": team.get("name", "Unknown"),
                    "manager": team.get("managers", [{}])[0].get("nickname", "Unknown"),
                    "team_id": team.get("team_id"),
                    "record": f"{team.get('team_standings', {}).get('wins', 0)}-{team.get('team_standings', {}).get('losses', 0)}"
                }
                waiver_order.append(waiver_info)
                
            return {
                "action": "waiver_recommendations",
                "waiver_order": waiver_order,
                "total_teams": len(waiver_order)
            }
            
        else:
            return {"error": f"Unknown action '{action}'. Available: weekly_analysis, season_strategy, opponent_analysis, waiver_recommendations"}
            
    except Exception as e:
        return {"error": f"Error in strategy_advisor({action}): {str(e)}"}

@mcp.tool()  
async def clear_cache() -> dict:
    """Clear all cached data (web scraper cache and reset authentication)."""
    try:
        # Clear web scraper cache
        cache_dir = server_state['web_scraper'].cache_dir
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
            cache_dir.mkdir(parents=True, exist_ok=True)
            
        # Reset authentication state to force refresh
        server_state['authenticated'] = False
        server_state['oauth_client'] = None
        server_state['game'] = None
        server_state['league'] = None
        server_state['team'] = None
        
        return {
            "status": "success",
            "message": "All caches cleared and authentication reset",
            "web_cache_cleared": True,
            "auth_reset": True
        }
        
    except Exception as e:
        return {"error": f"Error clearing cache: {str(e)}"}

def main():
    """Main entry point."""
    mcp.run()

if __name__ == "__main__":
    main()