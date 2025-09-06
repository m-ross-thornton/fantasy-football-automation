"""
Fantasy Football Web Scraper

Fetches real-time NFL player stats, projections, and news from various sources
for use in fantasy football analysis and predictions.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np
import json
import time
import re
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import urllib.parse
import logging
from dataclasses import dataclass
from pathlib import Path

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class PlayerData:
    """Data class for player information."""
    name: str
    position: str
    team: str
    stats: Dict[str, Any]
    projections: Dict[str, Any]
    news: List[str]
    last_updated: datetime

class FantasyWebScraper:
    """Main scraper class for fantasy football data."""
    
    def __init__(self, cache_dir: str = "data/cache"):
        """
        Initialize the scraper with caching capabilities.
        
        Args:
            cache_dir: Directory to store cached data
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Request headers to avoid being blocked
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 1.0  # seconds between requests
        
        # Team abbreviation mappings
        self.team_mappings = {
            'ARI': 'Arizona Cardinals', 'ATL': 'Atlanta Falcons', 'BAL': 'Baltimore Ravens',
            'BUF': 'Buffalo Bills', 'CAR': 'Carolina Panthers', 'CHI': 'Chicago Bears',
            'CIN': 'Cincinnati Bengals', 'CLE': 'Cleveland Browns', 'DAL': 'Dallas Cowboys',
            'DEN': 'Denver Broncos', 'DET': 'Detroit Lions', 'GB': 'Green Bay Packers',
            'HOU': 'Houston Texans', 'IND': 'Indianapolis Colts', 'JAX': 'Jacksonville Jaguars',
            'KC': 'Kansas City Chiefs', 'LAC': 'Los Angeles Chargers', 'LAR': 'Los Angeles Rams',
            'LV': 'Las Vegas Raiders', 'MIA': 'Miami Dolphins', 'MIN': 'Minnesota Vikings',
            'NE': 'New England Patriots', 'NO': 'New Orleans Saints', 'NYG': 'New York Giants',
            'NYJ': 'New York Jets', 'PHI': 'Philadelphia Eagles', 'PIT': 'Pittsburgh Steelers',
            'SEA': 'Seattle Seahawks', 'SF': 'San Francisco 49ers', 'TB': 'Tampa Bay Buccaneers',
            'TEN': 'Tennessee Titans', 'WAS': 'Washington Commanders'
        }
    
    def _rate_limit(self):
        """Implement rate limiting between requests."""
        current_time = time.time()
        time_since_last_request = current_time - self.last_request_time
        if time_since_last_request < self.min_request_interval:
            time.sleep(self.min_request_interval - time_since_last_request)
        self.last_request_time = time.time()
    
    def _make_request(self, url: str, params: Dict = None) -> requests.Response:
        """
        Make a HTTP request with rate limiting and error handling.
        
        Args:
            url: URL to fetch
            params: Query parameters
            
        Returns:
            Response object
        """
        self._rate_limit()
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            response.raise_for_status()
            return response
        except requests.RequestException as e:
            logger.error(f"Request failed for {url}: {e}")
            raise
    
    def _cache_data(self, key: str, data: Any, ttl_hours: int = 1):
        """Cache data with TTL."""
        cache_file = self.cache_dir / f"{key}.json"
        cache_data = {
            'data': data,
            'timestamp': datetime.now().isoformat(),
            'ttl_hours': ttl_hours
        }
        with open(cache_file, 'w') as f:
            json.dump(cache_data, f, default=str)
    
    def _get_cached_data(self, key: str) -> Optional[Any]:
        """Retrieve cached data if still valid."""
        cache_file = self.cache_dir / f"{key}.json"
        if not cache_file.exists():
            return None
            
        try:
            with open(cache_file, 'r') as f:
                cache_data = json.load(f)
            
            cached_time = datetime.fromisoformat(cache_data['timestamp'])
            ttl = timedelta(hours=cache_data['ttl_hours'])
            
            if datetime.now() - cached_time < ttl:
                return cache_data['data']
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.warning(f"Cache file {cache_file} is corrupted: {e}")
        
        return None
    
    def get_espn_player_stats(self, week: int = None, season: int = 2025) -> pd.DataFrame:
        """
        Scrape ESPN fantasy player stats.
        
        Args:
            week: NFL week (None for season totals)
            season: NFL season year
            
        Returns:
            DataFrame with player stats
        """
        cache_key = f"espn_stats_{season}_{week or 'season'}"
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            return pd.DataFrame(cached_data)
        
        all_players = []
        positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DST']
        
        for position in positions:
            try:
                # ESPN Fantasy API endpoint (public data)
                url = f"https://fantasy.espn.com/apis/v3/games/ffl/seasons/{season}/segments/0/leaguedefaults/1"
                
                params = {
                    'view': 'kona_player_info'
                }
                
                if week:
                    params['scoringPeriodId'] = week
                
                response = self._make_request(url, params)
                data = response.json()
                
                # Parse ESPN player data
                if 'players' in data:
                    for player in data['players']:
                        if player.get('player', {}).get('defaultPositionId') == self._get_espn_position_id(position):
                            player_info = self._parse_espn_player(player)
                            if player_info:
                                all_players.append(player_info)
                
                time.sleep(0.5)  # Additional delay between position requests
                
            except Exception as e:
                logger.error(f"Error fetching ESPN data for {position}: {e}")
                continue
        
        df = pd.DataFrame(all_players)
        if not df.empty:
            self._cache_data(cache_key, df.to_dict('records'), ttl_hours=1)
        
        return df
    
    def get_fantasypros_projections(self, week: int = None, scoring: str = 'PPR') -> pd.DataFrame:
        """
        Scrape FantasyPros weekly projections.
        
        Args:
            week: NFL week (None for ROS projections)
            scoring: Scoring system ('PPR', 'HALF', 'STD')
            
        Returns:
            DataFrame with projections
        """
        cache_key = f"fantasypros_{scoring}_{week or 'ros'}"
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            return pd.DataFrame(cached_data)
        
        all_projections = []
        positions = ['qb', 'rb', 'wr', 'te', 'k', 'dst']
        
        for position in positions:
            try:
                # FantasyPros projections URL
                base_url = f"https://www.fantasypros.com/nfl/projections/{position}.php"
                params = {
                    'scoring': scoring.lower(),
                }
                
                if week:
                    params['week'] = week
                
                response = self._make_request(base_url, params)
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Parse the projections table
                projections = self._parse_fantasypros_table(soup, position)
                all_projections.extend(projections)
                
                time.sleep(1)  # Be respectful with requests
                
            except Exception as e:
                logger.error(f"Error fetching FantasyPros data for {position}: {e}")
                continue
        
        df = pd.DataFrame(all_projections)
        if not df.empty:
            self._cache_data(cache_key, df.to_dict('records'), ttl_hours=6)
        
        return df
    
    def get_player_news(self, player_names: List[str] = None, limit: int = 50) -> List[Dict]:
        """
        Scrape recent player news and injury reports.
        
        Args:
            player_names: Specific players to get news for (None for general news)
            limit: Maximum number of news items
            
        Returns:
            List of news items
        """
        cache_key = f"player_news_{hash(str(player_names)) if player_names else 'general'}"
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            return cached_data
        
        news_items = []
        
        try:
            # NFL.com news
            nfl_news = self._get_nfl_news(player_names, limit // 2)
            news_items.extend(nfl_news)
            
            # ESPN news
            espn_news = self._get_espn_news(player_names, limit // 2)
            news_items.extend(espn_news)
            
        except Exception as e:
            logger.error(f"Error fetching player news: {e}")
        
        # Sort by recency and limit
        news_items = sorted(news_items, key=lambda x: x.get('date', ''), reverse=True)[:limit]
        
        self._cache_data(cache_key, news_items, ttl_hours=0.5)  # News expires quickly
        return news_items
    
    def get_weekly_matchups(self, week: int, season: int = 2025) -> pd.DataFrame:
        """
        Get NFL weekly matchup information and implied game stats.
        
        Args:
            week: NFL week
            season: NFL season
            
        Returns:
            DataFrame with matchup data
        """
        cache_key = f"matchups_{season}_week_{week}"
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            return pd.DataFrame(cached_data)
        
        try:
            # ESPN NFL schedule
            url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
            params = {
                'dates': season,
                'week': week,
                'seasontype': 2  # Regular season
            }
            
            response = self._make_request(url, params)
            data = response.json()
            
            matchups = []
            if 'events' in data:
                for game in data['events']:
                    matchup_info = self._parse_espn_matchup(game)
                    if matchup_info:
                        matchups.append(matchup_info)
            
            df = pd.DataFrame(matchups)
            if not df.empty:
                self._cache_data(cache_key, df.to_dict('records'), ttl_hours=12)
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching matchup data: {e}")
            return pd.DataFrame()
    
    def get_injury_report(self) -> pd.DataFrame:
        """
        Get current NFL injury report.
        
        Returns:
            DataFrame with injury information
        """
        cache_key = "injury_report"
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            return pd.DataFrame(cached_data)
        
        try:
            url = "https://www.espn.com/nfl/injuries"
            response = self._make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            injuries = self._parse_injury_report(soup)
            df = pd.DataFrame(injuries)
            
            if not df.empty:
                self._cache_data(cache_key, df.to_dict('records'), ttl_hours=2)
            
            return df
            
        except Exception as e:
            logger.error(f"Error fetching injury report: {e}")
            return pd.DataFrame()
    
    # Helper methods for parsing data
    def _get_espn_position_id(self, position: str) -> int:
        """Map position to ESPN position ID."""
        position_map = {
            'QB': 1, 'RB': 2, 'WR': 3, 'TE': 4, 'K': 5, 'DST': 16
        }
        return position_map.get(position, 0)
    
    def _parse_espn_player(self, player_data: Dict) -> Optional[Dict]:
        """Parse ESPN player data."""
        try:
            player = player_data.get('player', {})
            
            return {
                'name': player.get('fullName', ''),
                'position': self._get_position_from_id(player.get('defaultPositionId', 0)),
                'team': self._get_team_from_id(player.get('proTeamId', 0)),
                'ownership_percent': player_data.get('ownership', {}).get('percentOwned', 0),
                'projected_points': player_data.get('player', {}).get('outlook', {}).get('projectedScore', 0),
                'last_week_points': self._get_last_week_points(player_data),
                'season_points': self._get_season_points(player_data)
            }
        except Exception:
            return None
    
    def _parse_fantasypros_table(self, soup: BeautifulSoup, position: str) -> List[Dict]:
        """Parse FantasyPros projection table."""
        projections = []
        
        try:
            table = soup.find('table', {'id': 'data'})
            if not table:
                return projections
            
            headers = [th.text.strip() for th in table.find('thead').find_all('th')]
            
            for row in table.find('tbody').find_all('tr'):
                cells = [td.text.strip() for td in row.find_all('td')]
                if len(cells) >= len(headers):
                    player_data = dict(zip(headers, cells))
                    
                    # Clean and standardize player name
                    if 'Player' in player_data:
                        name_parts = player_data['Player'].split()
                        if len(name_parts) >= 2:
                            projections.append({
                                'name': ' '.join(name_parts[:-1]),  # Remove team abbreviation
                                'team': name_parts[-1] if len(name_parts[-1]) <= 3 else '',
                                'position': position.upper(),
                                'projections': {k: v for k, v in player_data.items() if k != 'Player'}
                            })
                            
        except Exception as e:
            logger.error(f"Error parsing FantasyPros table: {e}")
        
        return projections
    
    def _get_nfl_news(self, player_names: List[str], limit: int) -> List[Dict]:
        """Get news from NFL.com."""
        news_items = []
        
        try:
            url = "https://www.nfl.com/news/"
            response = self._make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Parse news articles
            articles = soup.find_all('article', limit=limit)
            
            for article in articles:
                title_elem = article.find('h3') or article.find('h2')
                if title_elem:
                    title = title_elem.text.strip()
                    
                    # Filter for player-specific news if requested
                    if player_names:
                        if not any(name.lower() in title.lower() for name in player_names):
                            continue
                    
                    news_items.append({
                        'title': title,
                        'source': 'NFL.com',
                        'date': datetime.now().isoformat(),
                        'url': article.get('href', ''),
                        'summary': article.find('p').text.strip() if article.find('p') else ''
                    })
                    
        except Exception as e:
            logger.error(f"Error fetching NFL news: {e}")
        
        return news_items
    
    def _get_espn_news(self, player_names: List[str], limit: int) -> List[Dict]:
        """Get news from ESPN."""
        news_items = []
        
        try:
            url = "https://www.espn.com/nfl/news"
            response = self._make_request(url)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Parse news articles
            articles = soup.find_all('article', limit=limit)
            
            for article in articles:
                title_elem = article.find('h1') or article.find('h2')
                if title_elem:
                    title = title_elem.text.strip()
                    
                    # Filter for player-specific news if requested
                    if player_names:
                        if not any(name.lower() in title.lower() for name in player_names):
                            continue
                    
                    news_items.append({
                        'title': title,
                        'source': 'ESPN',
                        'date': datetime.now().isoformat(),
                        'url': article.get('href', ''),
                        'summary': article.find('p').text.strip() if article.find('p') else ''
                    })
                    
        except Exception as e:
            logger.error(f"Error fetching ESPN news: {e}")
        
        return news_items
    
    def _parse_espn_matchup(self, game_data: Dict) -> Optional[Dict]:
        """Parse ESPN matchup data."""
        try:
            competitors = game_data.get('competitions', [{}])[0].get('competitors', [])
            if len(competitors) != 2:
                return None
            
            home_team = competitors[0] if competitors[0].get('homeAway') == 'home' else competitors[1]
            away_team = competitors[1] if competitors[1].get('homeAway') == 'away' else competitors[0]
            
            return {
                'home_team': home_team.get('team', {}).get('abbreviation', ''),
                'away_team': away_team.get('team', {}).get('abbreviation', ''),
                'game_time': game_data.get('date', ''),
                'home_score': home_team.get('score', 0),
                'away_score': away_team.get('score', 0),
                'status': game_data.get('status', {}).get('type', {}).get('name', ''),
                'venue': game_data.get('competitions', [{}])[0].get('venue', {}).get('fullName', ''),
                'weather': self._get_weather_info(game_data)
            }
        except Exception:
            return None
    
    def _parse_injury_report(self, soup: BeautifulSoup) -> List[Dict]:
        """Parse ESPN injury report."""
        injuries = []
        
        try:
            # Look for injury report tables or sections
            injury_sections = soup.find_all('div', class_='Table__ScrollerWrapper')
            
            for section in injury_sections:
                table = section.find('table')
                if not table:
                    continue
                
                rows = table.find_all('tr')[1:]  # Skip header
                
                for row in rows:
                    cells = row.find_all('td')
                    if len(cells) >= 4:
                        injuries.append({
                            'player_name': cells[0].text.strip(),
                            'team': cells[1].text.strip(),
                            'position': cells[2].text.strip(),
                            'injury': cells[3].text.strip(),
                            'status': cells[4].text.strip() if len(cells) > 4 else '',
                            'last_updated': datetime.now().isoformat()
                        })
                        
        except Exception as e:
            logger.error(f"Error parsing injury report: {e}")
        
        return injuries
    
    def _get_position_from_id(self, position_id: int) -> str:
        """Convert ESPN position ID to standard position."""
        id_map = {1: 'QB', 2: 'RB', 3: 'WR', 4: 'TE', 5: 'K', 16: 'DST'}
        return id_map.get(position_id, 'UNKNOWN')
    
    def _get_team_from_id(self, team_id: int) -> str:
        """Convert ESPN team ID to team abbreviation."""
        # This would need a complete mapping - simplified for example
        team_map = {1: 'ATL', 2: 'BUF', 3: 'CHI', 4: 'CIN', 5: 'CLE', 6: 'DAL'}
        return team_map.get(team_id, 'UNK')
    
    def _get_last_week_points(self, player_data: Dict) -> float:
        """Extract last week points from player data."""
        return 0.0  # Placeholder - would parse actual stats
    
    def _get_season_points(self, player_data: Dict) -> float:
        """Extract season points from player data."""
        return 0.0  # Placeholder - would parse actual stats
    
    def _get_weather_info(self, game_data: Dict) -> Dict:
        """Extract weather information from game data."""
        return {}  # Placeholder - would parse weather data


# Factory function for easy import
def create_scraper(cache_dir: str = "data/cache") -> FantasyWebScraper:
    """Create a configured FantasyWebScraper instance."""
    return FantasyWebScraper(cache_dir)


if __name__ == "__main__":
    # Example usage
    scraper = create_scraper()
    
    # Get current week projections
    projections = scraper.get_fantasypros_projections(week=1)
    print(f"Found {len(projections)} player projections")
    
    # Get injury report
    injuries = scraper.get_injury_report()
    print(f"Found {len(injuries)} injury reports")
    
    # Get player news
    news = scraper.get_player_news(limit=10)
    print(f"Found {len(news)} news items")