# Yahoo Fantasy Football MCP Server

An MCP (Model Context Protocol) server for managing Yahoo Fantasy Football teams with advanced analytics and machine learning predictions.

## Features

### Core Yahoo Fantasy API Integration
- **Auto-Authentication**: Automatic OAuth2 authentication on server startup
- **League Management**: Get league info, positions, scoring settings
- **Roster Management**: View current team, available players
- **Player Transactions**: Add/drop players, waiver claims
- **Lineup Setting**: Automatically set optimal lineups
- **Matchup Analysis**: Weekly matchup insights

### Advanced Analytics & ML Predictions
- **Historical Data Loading**: Loads 2022-2024 fantasy data
- **Machine Learning Models**: Gradient Boosting and Random Forest
- **Player Predictions**: Weekly fantasy point predictions
- **Lineup Optimization**: Linear programming-based optimal lineups
- **Consistency Analysis**: Player volatility and reliability metrics
- **Defense vs Position**: Opponent matchup analysis

## Installation

1. Install dependencies:
```bash
pip install -e .
```

2. Set up your Yahoo Fantasy credentials in `oauth2.json`:
```json
{
    "consumer_key": "your_yahoo_consumer_key",
    "consumer_secret": "your_yahoo_consumer_secret"
}
```

3. Place your data files in the `data/` directory:
   - `pbp-{year}.csv` - Play-by-play data
   - `FantasyPros_PPR_{year}.csv` - PPR scoring data  
   - `FantasyPros_ff_{position}_{year}.csv` - Position-specific data
   - `nfl_games_{year}.csv` - NFL games/schedule
   - `schedule2025.csv` - 2025 NFL schedule
   - `2025_players.csv` - Current player data

## MCP Server Setup

Add to your Claude Code MCP configuration:

```json
{
  "mcpServers": {
    "yahoo-fantasy-football": {
      "command": "python",
      "args": ["/path/to/ff_project/mcp_server.py"],
      "env": {
        "PYTHONPATH": "/path/to/ff_project"
      }
    }
  }
}
```

## Available Tools

### Authentication & Setup
- `authenticate`: Connect to Yahoo Fantasy API
- `load_historical_data`: Load and prepare historical data for ML models

### League & Team Management  
- `get_league_info`: Get league positions, scoring, current week
- `get_my_team`: View current roster and lineup
- `get_available_players`: Search free agents and waiver wire

### Player Analysis
- `get_player_stats`: Detailed player statistics
- `predict_player_points`: ML-powered weekly predictions
- `player_consistency_analysis`: Analyze player volatility

### Lineup Optimization
- `optimize_lineup`: Generate optimal lineup using ML predictions
- `set_lineup`: Set starting lineup for specific week
- `analyze_matchups`: Weekly matchup analysis

### Roster Transactions
- `add_drop_players`: Add/drop player transactions  
- `waiver_claim`: Submit waiver wire claims

## Usage Examples

### Basic Workflow

1. **Check Server Status** (authentication is automatic):
   ```
   Call: status
   ```

2. **Load Historical Data**:
   ```
   Call: load_historical_data
   Args: {"years": [2022, 2023, 2024]}
   ```

3. **Get Predictions**:
   ```
   Call: predict_player_points  
   Args: {"week": 1, "position": "RB", "top_n": 10}
   ```

4. **Optimize Lineup**:
   ```
   Call: optimize_lineup
   Args: {"week": 1}
   ```

5. **Set Lineup**:
   ```
   Call: set_lineup
   Args: {
     "week": 1,
     "lineup": [
       {"player_id": "12345", "position": "QB"},
       {"player_id": "67890", "position": "RB"}
     ]
   }
   ```

### Advanced Analytics

- **Player Consistency**: Find reliable players with low volatility
- **Matchup Analysis**: Identify favorable opponent matchups
- **Waiver Targets**: Discover undervalued available players

## Model Features

The ML model uses these features for predictions:
- **Recent Performance**: Exponentially weighted averages (3, 5 games)
- **Consistency Metrics**: Standard deviation, min/max points
- **Matchup Data**: Defense vs position allowance  
- **Team Context**: Play volume, pass/run ratios
- **Schedule**: Opponent strength, bye weeks

## Data Sources

- **FantasyPros**: Player rankings and projections
- **NFL Savant**: Play-by-play data for team analysis
- **Yahoo Fantasy**: Live roster and league data
- **NFL Official**: Games and schedule data

## Testing

Run the test script to verify server functionality:
```bash
python test_server.py
```

## Architecture

The server consists of three main components:

1. **MCP Server** (`mcp_server.py`): Handles tool requests and responses
2. **Data Loader** (`data_loader.py`): Processes historical fantasy data  
3. **ML Predictor** (`ml_predictor.py`): Machine learning models and optimization

## Contributing

1. Add new tools by extending the `_setup_handlers` method
2. Enhance ML features by updating `FantasyPointsPredictor`
3. Improve data processing in `FantasyDataLoader`
4. Test changes with `test_server.py`