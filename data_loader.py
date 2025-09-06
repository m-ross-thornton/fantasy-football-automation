"""
Data loading utilities for fantasy football analytics.
Adapted from ff_data.ipynb notebook.
"""

import pandas as pd
import numpy as np
import json
import re
from pathlib import Path
from typing import List, Dict, Tuple, Optional

class FantasyDataLoader:
    """Loads and processes fantasy football data."""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        
        # NFL team mappings
        self.teams = {
            'ARI': 'Arizona Cardinals',
            'ATL': 'Atlanta Falcons', 
            'BAL': 'Baltimore Ravens',
            'BUF': 'Buffalo Bills',
            'CAR': 'Carolina Panthers',
            'CHI': 'Chicago Bears',
            'CIN': 'Cincinnati Bengals',
            'CLE': 'Cleveland Browns',
            'DAL': 'Dallas Cowboys',
            'DEN': 'Denver Broncos',
            'DET': 'Detroit Lions',
            'GB': 'Green Bay Packers',
            'HOU': 'Houston Texans',
            'IND': 'Indianapolis Colts',
            'JAX': 'Jacksonville Jaguars',
            'KC': 'Kansas City Chiefs',
            'LAC': 'Los Angeles Chargers',
            'LAR': 'Los Angeles Rams',
            'LV': 'Las Vegas Raiders',
            'MIA': 'Miami Dolphins',
            'MIN': 'Minnesota Vikings',
            'NE': 'New England Patriots',
            'NO': 'New Orleans Saints',
            'NYG': 'New York Giants',
            'NYJ': 'New York Jets',
            'PHI': 'Philadelphia Eagles',
            'PIT': 'Pittsburgh Steelers',
            'SEA': 'Seattle Seahawks',
            'SF': 'San Francisco 49ers',
            'TB': 'Tampa Bay Buccaneers',
            'TEN': 'Tennessee Titans',
            'WAS': 'Washington Commanders'
        }
        
        self.full_abbv_teams = {name: t for t, name in self.teams.items()}
        self.positions = ['QB', 'RB', 'WR', 'TE', 'K', 'DST']
        
    def load_pbp_data(self, year: int) -> pd.DataFrame:
        """Load play-by-play data for a given year."""
        pbp_filename = self.data_dir / f'pbp-{year}.csv'
        if not pbp_filename.exists():
            raise FileNotFoundError(f"PBP data file not found: {pbp_filename}")
            
        pbp_data = pd.read_csv(pbp_filename).dropna(how='all', axis=1).dropna(how='all')
        pbp_data.loc[pbp_data['OffenseTeam'] == 'LA', 'OffenseTeam'] = 'LAR'
        pbp_data.loc[pbp_data['DefenseTeam'] == 'LA', 'DefenseTeam'] = 'LAR'
        pbp_data = pbp_data.rename(columns={'SeasonYear': 'season'})
        return pbp_data

    def load_ppr_data(self, year: int) -> pd.DataFrame:
        """Load PPR fantasy data for a given year."""
        ppr_filename = self.data_dir / f'FantasyPros_PPR_{year}.csv'
        if not ppr_filename.exists():
            raise FileNotFoundError(f"PPR data file not found: {ppr_filename}")
            
        ppr_data = pd.read_csv(ppr_filename).dropna(how='all', axis=1).dropna(how='all')
        ppr_data["season"] = year
        ppr_data = ppr_data.rename(columns={'Player': 'player_name', 'Pos': 'position', 'Team': 'team'})
        return ppr_data

    def load_position_data(self, position: str, year: int) -> pd.DataFrame:
        """Load position-specific fantasy data."""
        pos_filename = self.data_dir / f'FantasyPros_ff_{position}_{year}.csv'
        if not pos_filename.exists():
            raise FileNotFoundError(f"Position data file not found: {pos_filename}")
            
        pos_data = pd.read_csv(pos_filename).dropna(how='all', axis=1).dropna(how='all')
        pos_data["position"] = position
        pos_data["season"] = year
        return pos_data

    def load_nfl_games(self, year: int) -> pd.DataFrame:
        """Load NFL games data for schedule information."""
        nfl_filename = self.data_dir / f'nfl_games_{year}.csv'
        if not nfl_filename.exists():
            raise FileNotFoundError(f"NFL games file not found: {nfl_filename}")
            
        nfl = pd.read_csv(nfl_filename)
        nfl['winner'] = nfl['Winner/tie'].map(self.full_abbv_teams)
        nfl['loser'] = nfl['Loser/tie'].map(self.full_abbv_teams)
        nfl['season'] = year
        return nfl[['winner', 'loser', 'Week', 'Date', 'season']]

    def load_player_data(self, year: int, positions: Optional[List[str]] = None) -> pd.DataFrame:
        """Load all player data for a given year."""
        if positions is None:
            positions = self.positions
            
        pos_df = pd.DataFrame()
        for pos in positions:
            try:
                pos_data = self.load_position_data(pos, year)
                pos_df = pd.concat([pos_df, pos_data], ignore_index=True)
            except FileNotFoundError:
                print(f"Warning: Position data for {pos} {year} not found, skipping...")
                continue
                
        if not pos_df.empty:
            pos_df[["player_name", "team"]] = pos_df["Player"].str.split(r" \(", expand=True)
            pos_df["team"] = pos_df["team"].str.rstrip(")").str.replace('JAC', 'JAX')
        
        return pos_df

    def load_draft_data(self) -> pd.DataFrame:
        """Load 2025 draft data."""
        draft_filename = self.data_dir / 'FantasyPros_Draft_2025.csv'
        if not draft_filename.exists():
            raise FileNotFoundError(f"Draft data file not found: {draft_filename}")
            
        players_2025_df = pd.read_csv(draft_filename)
        players_2025_df['season'] = 2025
        players_2025_df['position'] = players_2025_df['POS'].str.replace(r'\d', '', regex=True)
        players_2025_df = players_2025_df.rename(columns={"TEAM": "team", "PLAYER NAME": "player_name"})
        return players_2025_df

    def get_schedule(self) -> pd.DataFrame:
        """Load and process 2025 NFL schedule."""
        schedule_filename = self.data_dir / 'schedule2025.csv'
        if not schedule_filename.exists():
            raise FileNotFoundError(f"Schedule file not found: {schedule_filename}")
            
        schedule = pd.read_csv(schedule_filename)
        schedule = schedule.map(lambda x: x.strip('@').replace('Bye', 'BYE') if isinstance(x, str) else x)
        schedule['team'] = schedule['TEAM'].apply(lambda x: self.full_abbv_teams.get(x, x))
        
        schedule_long = pd.melt(
            schedule,
            id_vars='team',
            value_vars=[str(i) for i in range(1, 19)],
            var_name='week',
            value_name='opponent'
        )
        schedule_long['week'] = schedule_long['week'].astype(int)
        return schedule_long

    def get_2025_players(self) -> pd.DataFrame:
        """Load and process 2025 player data."""
        players_filename = self.data_dir / '2025_players.csv'
        if not players_filename.exists():
            raise FileNotFoundError(f"2025 players file not found: {players_filename}")
            
        players_2025_df = pd.read_csv(players_filename)
        players_2025_df['season'] = 2025
        players_2025_df['week'] = 1
        
        # Process position data
        players_2025_df['position'] = players_2025_df['eligible_positions'].fillna("[]").apply(
            lambda x: json.loads(re.sub("'", '"', x))[0] if x != "[]" else "Unknown"
        )
        players_2025_df['player_name'] = players_2025_df['name']
        players_2025_df.loc[players_2025_df['position'] == 'DEF', 'position'] = 'DST'
        players_2025_df['team'] = players_2025_df['team'].apply(
            lambda x: self.full_abbv_teams.get(x, x) if pd.notna(x) else x
        )
        
        # Add schedule information
        schedule_long = self.get_schedule()
        players_2025_df = pd.merge(players_2025_df, schedule_long, on=['team', 'week'], how='inner')
        
        return players_2025_df

    def load_all_data(self, years: List[int]) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Load all historical data for the specified years."""
        pbp_df = pd.DataFrame()
        ppr_df = pd.DataFrame()
        player_df = pd.DataFrame()
        games_df = pd.DataFrame()
        
        for year in years:
            try:
                pbp_df = pd.concat([pbp_df, self.load_pbp_data(year)], ignore_index=True)
                ppr_df = pd.concat([ppr_df, self.load_ppr_data(year)], ignore_index=True)
                games_df = pd.concat([games_df, self.load_nfl_games(year)], ignore_index=True)
                player_df = pd.concat([player_df, self.load_player_data(year)], ignore_index=True)
            except FileNotFoundError as e:
                print(f"Warning: Could not load data for {year}: {e}")
                continue
        
        # Join player and PPR data
        if not player_df.empty and not ppr_df.empty:
            player_data = player_df.join(
                ppr_df.set_index(['player_name', 'season', 'team', 'position']), 
                on=['player_name', 'season', 'team', 'position'], 
                rsuffix='_ppr'
            )
        else:
            player_data = player_df
        
        # Load draft data
        try:
            draft_df = self.load_draft_data()
        except FileNotFoundError:
            print("Warning: Draft data not found, creating empty DataFrame")
            draft_df = pd.DataFrame()
        
        return pbp_df, games_df, player_data, draft_df

    def create_game_points_dataframe(self, player_df: pd.DataFrame, games_df: pd.DataFrame) -> pd.DataFrame:
        """Create weekly game points dataframe with advanced features."""
        
        # Create opponent mapping from games data
        winner_df = games_df[["winner", "loser", "Week", "season"]].rename(
            columns={"winner": "team", "loser": "opponent"}
        )
        loser_df = games_df[["loser", "winner", "Week", "season"]].rename(
            columns={"loser": "team", "winner": "opponent"}
        )
        long_df = pd.concat([winner_df, loser_df], ignore_index=True)
        
        # Create pivot table for schedule
        pivot_df = long_df.pivot(index=["season", "team"], columns="Week", values="opponent")
        pivot_df = pivot_df.reset_index()
        pivot_df.columns.name = None
        pivot_df = pivot_df.rename(columns=lambda x: f"Week_{x}" if isinstance(x, int) else x)
        
        # Clean up columns
        week_cols = [col for col in pivot_df.columns if col.startswith('Week_')]
        pivot_df = pivot_df.dropna(thresh=5).fillna('BYE')
        
        # Join with player data
        merged_df = player_df.join(
            pivot_df.set_index(['season', 'team'])[[str(i) for i in range(1, 19)]],
            on=['season', 'team'],
            rsuffix='opp'
        )
        
        # Melt points and opponent data
        points_df = merged_df.melt(
            id_vars=['team', 'season', 'position', 'player_name'],
            value_vars=[str(i) for i in range(1, 19)],
            var_name='week',
            value_name='points'
        )
        
        opponent_df = merged_df.melt(
            id_vars=['team', 'season', 'position', 'player_name'],
            value_vars=[f'{i}opp' for i in range(1, 19)],
            var_name='week',
            value_name='opponent'
        )
        
        # Clean week columns
        points_df['week'] = points_df['week'].astype(int)
        opponent_df['week'] = opponent_df['week'].str.replace('opp', '').astype(int)
        
        # Merge points and opponent data
        game_points_df = pd.merge(
            points_df, opponent_df, 
            on=['team', 'season', 'position', 'player_name', 'week']
        )
        
        game_points_df = game_points_df.sort_values(['season', 'week'], ascending=True)
        game_points_df['points'] = game_points_df['points'].str.replace('BYE', '0').str.replace('-', '0').astype(float)
        
        # Add 2025 players
        try:
            players_2025_df = self.get_2025_players()
            game_points_df = pd.concat([
                game_points_df,
                players_2025_df[['player_name', 'position', 'week', 'season', 'team', 'opponent']]
            ], ignore_index=True)
        except FileNotFoundError:
            print("Warning: 2025 players data not found")
        
        return game_points_df

    def add_advanced_features(self, game_points_df: pd.DataFrame, pbp_df: pd.DataFrame) -> pd.DataFrame:
        """Add advanced features for ML model."""
        
        # Rolling averages and stats
        game_points_df['ewma3'] = game_points_df.groupby('player_name')['points'].transform(
            lambda x: x.shift(1).ewm(span=3).mean()
        )
        game_points_df['ewma5'] = game_points_df.groupby('player_name')['points'].transform(
            lambda x: x.shift(1).ewm(span=5).mean()
        )
        game_points_df['points_std_3'] = game_points_df.groupby('player_name')['points'].transform(
            lambda x: x.shift(1).rolling(window=3, min_periods=1).std()
        )
        game_points_df['points_std_5'] = game_points_df.groupby('player_name')['points'].transform(
            lambda x: x.shift(1).rolling(window=5, min_periods=1).std()
        )
        game_points_df['points_max_5'] = game_points_df.groupby('player_name')['points'].transform(
            lambda x: x.shift(1).rolling(window=5, min_periods=1).max()
        )
        game_points_df['points_min_5'] = game_points_df.groupby('player_name')['points'].transform(
            lambda x: x.shift(1).rolling(window=5, min_periods=1).min()
        )
        
        # Defense vs Position (DVP)
        dvp = game_points_df[game_points_df['opponent'] != 'BYE'].groupby(
            ['season', 'week', 'opponent', 'position'], as_index=False
        )['points'].sum()
        dvp['opponent_dvp_roll_5'] = dvp.groupby(['opponent', 'position'])['points'].transform(
            lambda x: x.shift(1).rolling(window=5, min_periods=1).mean()
        )
        game_points_df = game_points_df.join(
            dvp.set_index(['season', 'week', 'opponent', 'position'])['opponent_dvp_roll_5'],
            on=['season', 'week', 'opponent', 'position']
        )
        
        # Team pace and play calling
        if not pbp_df.empty:
            plays_per_game = pbp_df.groupby(['season', 'GameId', 'OffenseTeam']).size().reset_index(name='play_count')
            plays_per_game['play_count_rolling_3'] = plays_per_game.groupby(['season', 'OffenseTeam'])['play_count'].transform(
                lambda x: x.shift(1).rolling(window=3, min_periods=1).mean()
            )
            
            # Pass/Run ratio
            play_ratio = pbp_df.dropna(subset=['PlayType']).groupby(['GameId', 'OffenseTeam'])['PlayType'].apply(
                lambda x: (x == "PASS").sum() / ((x == "RUSH").sum() + 1)  # Add 1 to avoid division by zero
            ).reset_index()
            play_ratio['play_ratio_rolling_3'] = play_ratio.groupby('OffenseTeam')['PlayType'].transform(
                lambda x: x.shift(1).rolling(window=3, min_periods=1).mean()
            )
        
        return game_points_df