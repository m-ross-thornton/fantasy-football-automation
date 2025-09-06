#!/bin/bash

# NFL Game Notifier Script
# Sends prompts to Claude CLI one hour before each NFL game
# Usage: ./nfl_game_notifier.sh [setup|test|status]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCHEDULE_FILE="$SCRIPT_DIR/data/nfl_schedule_2025.csv"
PROMPT_TEMPLATE_FILE="$SCRIPT_DIR/game_prompt_template.txt"
LOG_FILE="$SCRIPT_DIR/nfl_notifier.log"
AT_JOBS_FILE="$SCRIPT_DIR/scheduled_jobs.txt"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_message() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$LOG_FILE"
    echo -e "${GREEN}[$(date '+%H:%M:%S')]${NC} $1"
}

error_message() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - ERROR: $1" >> "$LOG_FILE"
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

warning_message() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - WARNING: $1" >> "$LOG_FILE"
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

info_message() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

# Function to check if required files exist
check_dependencies() {
    info_message "Checking dependencies..."
    
    # Check if schedule file exists
    if [[ ! -f "$SCHEDULE_FILE" ]]; then
        error_message "Schedule file not found: $SCHEDULE_FILE"
        return 1
    fi
    
    # Check if prompt template exists
    if [[ ! -f "$PROMPT_TEMPLATE_FILE" ]]; then
        warning_message "Prompt template not found. Creating default template..."
        create_default_template
    fi
    
    # Check if claude command is available
    if ! command -v claude &> /dev/null; then
        error_message "Claude CLI not found. Please install claude CLI first."
        info_message "Install with: pip install claude-cli"
        return 1
    fi
    
    # Check if at command is available (for scheduling)
    if ! command -v at &> /dev/null; then
        error_message "The 'at' command is not available. Please install it."
        info_message "On macOS: brew install at"
        info_message "On Ubuntu/Debian: sudo apt-get install at"
        return 1
    fi
    
    log_message "All dependencies checked successfully"
    return 0
}

# Function to create default prompt template
create_default_template() {
    cat > "$PROMPT_TEMPLATE_FILE" << 'EOF'
🏈 NFL Game Alert - {{AWAY_TEAM}} @ {{HOME_TEAM}}

Game starting in 1 hour!
📅 Date: {{DATE}}
⏰ Time: {{TIME_PST}} PST
📺 TV: {{TV_NETWORK}}
🏟️ Matchup: {{AWAY_TEAM}} at {{HOME_TEAM}}

Fantasy Football Analysis Request:
- Please analyze the key fantasy relevant players for this matchup
- Check for any last-minute injury updates
- Provide start/sit recommendations if relevant
- Any weather concerns or other factors to consider

Use the team_management tool to check my current lineup and make recommendations if needed.
EOF
    
    log_message "Created default prompt template at $PROMPT_TEMPLATE_FILE"
}

# Function to convert date/time to at command format and calculate 1 hour before
schedule_game_alert() {
    local date="$1"
    local time_pst="$2"
    local away_team="$3"
    local home_team="$4"
    local tv_network="$5"
    
    # Convert PST time to 1 hour earlier
    local clean_time_pst=$(echo "$time_pst" | tr -d '"')
    local hour=$(echo "$clean_time_pst" | cut -d':' -f1)
    local minute=$(echo "$clean_time_pst" | cut -d':' -f2 | cut -d' ' -f1)
    local period=$(echo "$clean_time_pst" | grep -o '[AP]M')
    
    # Handle 12-hour to 24-hour conversion
    if [[ "$period" == "PM" && "$hour" != "12" ]]; then
        hour=$((hour + 12))
    elif [[ "$period" == "AM" && "$hour" == "12" ]]; then
        hour=0
    fi
    
    # Subtract 1 hour
    hour=$((hour - 1))
    
    # Handle hour wrap-around
    if [[ $hour -lt 0 ]]; then
        hour=23
        # Would need to adjust date here for day-before scheduling
        warning_message "Game alert would be scheduled for previous day - manual adjustment needed"
    fi
    
    # Format for at command: "HH:MM MM/DD/YYYY"
    local clean_date=$(echo "$date" | tr -d '"')
    local year=$(echo "$clean_date" | cut -d'-' -f1)
    local month=$(echo "$clean_date" | cut -d'-' -f2)
    local day=$(echo "$clean_date" | cut -d'-' -f3)
    local formatted_date="$month/$day/$year"
    local alert_time=$(printf "%02d:%02d %s" $hour $minute $formatted_date)
    
    # Create the command to execute
    local prompt_text=$(cat "$PROMPT_TEMPLATE_FILE" | \
        sed "s/{{AWAY_TEAM}}/$away_team/g" | \
        sed "s/{{HOME_TEAM}}/$home_team/g" | \
        sed "s/{{DATE}}/$date/g" | \
        sed "s/{{TIME_PST}}/$time_pst/g" | \
        sed "s/{{TV_NETWORK}}/$tv_network/g")
    
    # Create temp script for at to execute
    local temp_script=$(mktemp)
    local prompt_file=$(mktemp)
    
    # Write prompt to separate file to avoid quote issues
    printf '%s' "$prompt_text" > "$prompt_file"
    
    cat > "$temp_script" << EOF
#!/bin/bash
claude < "$prompt_file"
echo "Sent NFL game alert for $away_team @ $home_team at \$(date)" >> "$LOG_FILE"
rm "$temp_script" "$prompt_file"
EOF
    chmod +x "$temp_script"
    
    # Schedule with at command
    local job_output=$(echo "bash $temp_script" | at "$alert_time" 2>&1)
    local job_id=$(echo "$job_output" | grep -o 'job [0-9]*' | cut -d' ' -f2)
    
    if [[ -n "$job_id" ]]; then
        log_message "Scheduled alert for $away_team @ $home_team (Job ID: $job_id)"
        echo "$job_id,$date,$time_pst,$away_team,$home_team" >> "$AT_JOBS_FILE"
        return 0
    else
        error_message "Failed to schedule alert for $away_team @ $home_team"
        error_message "at command output: $job_output"
        return 1
    fi
}

# Function to setup all game alerts
setup_alerts() {
    info_message "Setting up NFL game alerts..."
    
    if ! check_dependencies; then
        error_message "Dependency check failed. Exiting."
        exit 1
    fi
    
    # Clear existing jobs file
    > "$AT_JOBS_FILE"
    
    local scheduled_count=0
    local failed_count=0
    
    # Read schedule file and schedule alerts
    while IFS=',' read -r week date time_et time_pst away_team home_team tv_network; do
        # Skip header line
        if [[ "$week" == "week" ]]; then
            continue
        fi
        
        # Remove quotes from fields
        date=$(echo "$date" | tr -d '"')
        time_pst=$(echo "$time_pst" | tr -d '"')
        away_team=$(echo "$away_team" | tr -d '"')
        home_team=$(echo "$home_team" | tr -d '"')
        tv_network=$(echo "$tv_network" | tr -d '"')
        
        # Check if game is in the future (macOS compatible date parsing)
        local clean_date=$(echo "$date" | tr -d '"')
        local clean_time=$(echo "$time_pst" | sed 's/ PST//' | tr -d '"')
        game_datetime=$(date -j -f "%Y-%m-%d %I:%M %p" "$clean_date $clean_time" +%s 2>/dev/null)
        if [[ $? -ne 0 ]]; then
            # Try without AM/PM if it's missing
            game_datetime=$(date -j -f "%Y-%m-%d %I:%M" "$date $(echo "$clean_time" | cut -d' ' -f1)" +%s 2>/dev/null)
        fi
        current_datetime=$(date +%s)
        
        if [[ $game_datetime -gt $current_datetime ]]; then
            if schedule_game_alert "$date" "$time_pst" "$away_team" "$home_team" "$tv_network"; then
                ((scheduled_count++))
            else
                ((failed_count++))
            fi
        else
            info_message "Skipping past game: $away_team @ $home_team on $date"
        fi
        
    done < "$SCHEDULE_FILE"
    
    log_message "Setup complete: $scheduled_count alerts scheduled, $failed_count failed"
    info_message "Setup complete: $scheduled_count alerts scheduled, $failed_count failed"
    
    if [[ $scheduled_count -gt 0 ]]; then
        info_message "Scheduled job IDs saved to: $AT_JOBS_FILE"
        info_message "View scheduled jobs with: atq"
    fi
}

# Function to test the alert system
test_alert() {
    info_message "Testing NFL game alert system..."
    
    if ! check_dependencies; then
        error_message "Dependency check failed. Exiting."
        exit 1
    fi
    
    # Create a test prompt
    local current_time=$(date +"%I:%M %p")
    local test_prompt=$(cat "$PROMPT_TEMPLATE_FILE" | \
        sed "s/{{AWAY_TEAM}}/Test Team A/g" | \
        sed "s/{{HOME_TEAM}}/Test Team B/g" | \
        sed "s/{{DATE}}/$(date +%Y-%m-%d)/g" | \
        sed "s/{{TIME_PST}}/$current_time PST/g" | \
        sed "s/{{TV_NETWORK}}/TEST/g")
    
    info_message "Test prompt that would be sent to Claude:"
    echo -e "${YELLOW}$test_prompt${NC}"
    echo ""
    
    read -p "Send this test prompt to Claude? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "$test_prompt" | claude
        log_message "Test alert sent successfully"
    else
        info_message "Test cancelled"
    fi
}

# Function to show status
show_status() {
    info_message "NFL Game Notifier Status"
    echo "=========================="
    
    # Check files
    echo "📁 Files:"
    echo "   Schedule: $(if [[ -f "$SCHEDULE_FILE" ]]; then echo "✅ Found"; else echo "❌ Missing"; fi)"
    echo "   Template: $(if [[ -f "$PROMPT_TEMPLATE_FILE" ]]; then echo "✅ Found"; else echo "❌ Missing"; fi)"
    echo "   Log: $(if [[ -f "$LOG_FILE" ]]; then echo "✅ $(wc -l < "$LOG_FILE") entries"; else echo "⚪ No log"; fi)"
    
    # Check dependencies
    echo ""
    echo "🔧 Dependencies:"
    echo "   Claude CLI: $(if command -v claude &> /dev/null; then echo "✅ Available"; else echo "❌ Missing"; fi)"
    echo "   at command: $(if command -v at &> /dev/null; then echo "✅ Available"; else echo "❌ Missing"; fi)"
    
    # Show scheduled jobs
    echo ""
    echo "⏰ Scheduled Jobs:"
    if [[ -f "$AT_JOBS_FILE" && -s "$AT_JOBS_FILE" ]]; then
        local job_count=$(wc -l < "$AT_JOBS_FILE")
        echo "   📅 $job_count games scheduled"
        echo "   🔍 View all: atq"
        echo "   📋 Next 3 upcoming:"
        head -3 "$AT_JOBS_FILE" | while IFS=',' read -r job_id date time team1 team2; do
            echo "     • $date $time - $team1 @ $team2 (Job: $job_id)"
        done
    else
        echo "   ⚪ No jobs scheduled"
    fi
}

# Function to clear all scheduled jobs
clear_alerts() {
    info_message "Clearing all scheduled NFL alerts..."
    
    if [[ -f "$AT_JOBS_FILE" ]]; then
        while IFS=',' read -r job_id date time team1 team2; do
            if atrm "$job_id" 2>/dev/null; then
                log_message "Removed job $job_id: $team1 @ $team2"
            else
                warning_message "Could not remove job $job_id (may have already run)"
            fi
        done < "$AT_JOBS_FILE"
        
        rm "$AT_JOBS_FILE"
        info_message "All alerts cleared"
    else
        info_message "No scheduled alerts found"
    fi
}

# Main script logic
case "${1:-}" in
    "setup")
        setup_alerts
        ;;
    "test")
        test_alert
        ;;
    "status")
        show_status
        ;;
    "clear")
        clear_alerts
        ;;
    *)
        echo "NFL Game Notifier"
        echo "Usage: $0 {setup|test|status|clear}"
        echo ""
        echo "Commands:"
        echo "  setup   - Schedule alerts for all upcoming NFL games"
        echo "  test    - Test the alert system with a sample prompt"
        echo "  status  - Show current status and scheduled jobs"
        echo "  clear   - Clear all scheduled alerts"
        echo ""
        echo "Files:"
        echo "  Schedule: $SCHEDULE_FILE"
        echo "  Template: $PROMPT_TEMPLATE_FILE"
        echo "  Log: $LOG_FILE"
        exit 1
        ;;
esac