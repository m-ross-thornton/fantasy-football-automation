# NFL Game Notifier

This script automatically sends prompts to Claude CLI one hour before each NFL game, helping you stay on top of fantasy football decisions and last-minute lineup changes.

## Files Created

- `nfl_game_notifier.sh` - Main script
- `nfl_schedule_2025.csv` - NFL schedule with PST times
- `game_prompt_template.txt` - Customizable prompt template
- `nfl_notifier.log` - Activity log (created when script runs)
- `scheduled_jobs.txt` - Tracks scheduled jobs (created when jobs are scheduled)

## Prerequisites

1. **Claude CLI** - Install with: `pip install claude-cli`
2. **at command** - For scheduling jobs
   - macOS: `brew install at`
   - Ubuntu/Debian: `sudo apt-get install at`

## Usage

### Initial Setup
```bash
# Make script executable (if not already)
chmod +x nfl_game_notifier.sh

# Check status and dependencies
./nfl_game_notifier.sh status

# Test the system (recommended first time)
./nfl_game_notifier.sh test

# Schedule all upcoming NFL game alerts
./nfl_game_notifier.sh setup
```

### Commands

| Command | Description |
|---------|-------------|
| `setup` | Schedule alerts for all upcoming NFL games |
| `test` | Send a test prompt to Claude to verify setup |
| `status` | Show current status and scheduled jobs |
| `clear` | Clear all scheduled alerts |

### Examples

```bash
# Schedule all game alerts
./nfl_game_notifier.sh setup

# Check what's scheduled
./nfl_game_notifier.sh status

# View system scheduled jobs
atq

# Clear all alerts if needed
./nfl_game_notifier.sh clear
```

## Customizing Prompts

Edit `game_prompt_template.txt` to customize what gets sent to Claude. Available placeholders:

- `{{AWAY_TEAM}}` - Away team name
- `{{HOME_TEAM}}` - Home team name
- `{{DATE}}` - Game date (YYYY-MM-DD)
- `{{TIME_PST}}` - Game time in PST
- `{{TV_NETWORK}}` - TV network

## How It Works

1. **Schedule Creation**: The script reads `nfl_schedule_2025.csv` and creates `at` jobs for each game
2. **Timing**: Jobs are scheduled for 1 hour before each game starts
3. **Execution**: When the scheduled time arrives, the script sends the customized prompt to Claude CLI
4. **Logging**: All activity is logged to `nfl_notifier.log`

## Schedule Data

The included schedule contains:
- Week 1-3 games (complete)
- Thanksgiving games (Week 11)
- Christmas Day games (Week 17)
- **Note**: You may need to update `nfl_schedule_2025.csv` with the complete season schedule

## Troubleshooting

### Common Issues

**"at command not available"**
```bash
# macOS
brew install at

# Ubuntu/Debian
sudo apt-get install at
```

**"Claude CLI not found"**
```bash
pip install claude-cli
```

**Jobs not executing**
- Check if `atd` daemon is running: `sudo launchctl list | grep at` (macOS)
- Verify jobs are scheduled: `atq`
- Check log file: `cat nfl_notifier.log`

### Adding More Games

To add more games to the schedule:
1. Edit `nfl_schedule_2025.csv`
2. Follow the format: `week,date,time_et,time_pst,away_team,home_team,tv_network`
3. Dates in YYYY-MM-DD format
4. Times in 12-hour format with AM/PM
5. Run `./nfl_game_notifier.sh setup` again

### Modifying Alert Timing

To change from "1 hour before" to a different time:
1. Edit the `schedule_game_alert()` function
2. Modify the line `hour=$((hour - 1))` to your desired offset
3. Update comments and messages accordingly

## Sample Output

When a job executes, Claude will receive a prompt like:

```
🏈 NFL Game Alert - Dallas Cowboys @ Philadelphia Eagles

Game starting in 1 hour!
📅 Date: 2025-09-04
⏰ Time: 5:20 PM PST
📺 TV: NBC
🏟️ Matchup: Dallas Cowboys at Philadelphia Eagles

Fantasy Football Analysis Request:
- Please analyze the key fantasy relevant players for this matchup
- Check for any last-minute injury updates using player_research with action "injury_report"
- Provide start/sit recommendations if relevant
...
```

## Logs and Monitoring

- **Activity Log**: `nfl_notifier.log` - All script activity
- **Scheduled Jobs**: `scheduled_jobs.txt` - Tracks what's been scheduled
- **System Jobs**: Use `atq` to see all scheduled jobs
- **Job History**: Use `at -l` to see job execution history

## Security Notes

- Jobs run with your user permissions
- Temporary scripts are created and automatically cleaned up
- No sensitive data is stored
- Claude CLI uses your existing authentication

## Contributing

To improve the schedule data or add features:
1. Update `nfl_schedule_2025.csv` with more complete schedule data
2. Modify `game_prompt_template.txt` for better fantasy analysis
3. Enhance error handling in the shell script
4. Add support for playoff games

---

**Note**: This is a seasonal tool. You'll need to update the schedule file for future NFL seasons.