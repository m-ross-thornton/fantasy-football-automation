# Fantasy Football Automation

A comprehensive fantasy football management system featuring a Model Context Protocol (MCP) server for Yahoo Fantasy Football integration and an automated NFL game notification system.

## 🏈 Features

### Yahoo Fantasy Football MCP Server
- **Team Management**: View roster, manage lineups, add/drop players
- **Player Research**: Comprehensive player analysis, injury reports, and trending data
- **Waiver Wire**: Automated waiver claims and FAAB bidding
- **Live Updates**: Real-time player news and injury status
- **Performance Analytics**: Advanced player statistics and projections

### NFL Game Notification System
- **Automated Alerts**: Sends Claude CLI prompts 1 hour before each NFL game
- **Complete 2025 Schedule**: All regular season and playoff games through Super Bowl LX
- **Smart Analysis**: Triggers comprehensive fantasy football analysis for each game
- **Customizable Prompts**: Template-based prompt system for personalized analysis

### Data Analysis & ML
- **Player Predictions**: Machine learning models for player performance forecasting
- **Web Scraping**: Automated data collection from fantasy football sources
- **Historical Analysis**: Multi-year NFL and fantasy data for trend analysis
- **Jupyter Notebooks**: Interactive data exploration and visualization

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Claude CLI installed (`pip install claude-cli`)
- Yahoo Developer App credentials
- `at` command for job scheduling (macOS: `brew install at`)

### Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/m-ross-thornton/fantasy-football-automation.git
   cd fantasy-football-automation
   ```

2. **Install dependencies**:
   ```bash
   uv sync
   ```

3. **Configure Yahoo API**:
   - Follow the [Authentication Guide](AUTHENTICATION_GUIDE.md)
   - Set up your Yahoo Developer App
   - Configure OAuth2 credentials

4. **Start the MCP Server**:
   ```bash
   uv run python ff_mcp_server.py
   ```

## 🔧 Components

### MCP Server (`ff_mcp_server.py`)
Model Context Protocol server providing fantasy football tools:
- `team_management`: Roster operations, lineups, transactions
- `player_research`: Player analysis, news, injury reports
- Yahoo Fantasy API integration with proper error handling

### NFL Game Notifier (`nfl_game_notifier.sh`)
Automated notification system:
```bash
# Schedule all game alerts
./nfl_game_notifier.sh setup

# Test the system
./nfl_game_notifier.sh test

# View status
./nfl_game_notifier.sh status

# Clear all alerts
./nfl_game_notifier.sh clear
```

### Data Analysis
- `ml_predictor.py`: Player performance prediction models
- `fantasy_web_scraper.py`: Web scraping for player data
- `data_loader.py`: Data processing and management utilities

## 📊 Data Sources

The project includes comprehensive fantasy football data:
- **Player Data**: 2025 player information and projections
- **Historical Stats**: NFL seasons 2022-2024 play-by-play data  
- **Fantasy Pros**: Rankings and projections by position
- **NFL Schedule**: Complete 2025 season with PST time conversion

## 🔗 Integration

### Claude Code MCP
Configure in Claude Code's MCP settings:
```json
{
  "mcpServers": {
    "fantasy_football": {
      "command": "uv",
      "args": ["run", "python", "/path/to/fantasy-football-automation/ff_mcp_server.py"],
      "cwd": "/path/to/fantasy-football-automation"
    }
  }
}
```

### Automated Prompts
The NFL notifier sends structured prompts to Claude CLI with:
- Game information and matchup analysis
- Player research and injury updates
- Waiver wire recommendations
- Lineup optimization suggestions

## 📝 Configuration Files

- `mcp_config.json`: MCP server configuration
- `oauth2.json`: Yahoo API credentials
- `game_prompt_template.txt`: Customizable notification template
- `pyproject.toml`: Python dependencies and project metadata

## 🧪 Testing

Run the comprehensive test suite:
```bash
uv run python -m pytest test_*.py -v
```

Tests cover:
- Yahoo API authentication
- MCP server functionality
- Web scraping reliability
- ML model predictions

## 📖 Documentation

- [MCP Server Guide](README_MCP.md): Detailed MCP server setup
- [Authentication Guide](AUTHENTICATION_GUIDE.md): Yahoo API setup
- [NFL Notifier Guide](NFL_NOTIFIER_README.md): Game notification system

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Submit a pull request

## 📄 License

This project is open source. See individual files for specific licensing terms.

## 🙏 Acknowledgments

- Yahoo Fantasy Sports API for data access
- Fantasy Pros for player rankings and projections  
- NFL for schedule and game data
- Claude Code for MCP integration capabilities

---

*Built with [Claude Code](https://claude.ai/code) for automated fantasy football management*