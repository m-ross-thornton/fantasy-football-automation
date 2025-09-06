"""
Machine Learning predictor for fantasy football points.
Adapted from ff_data.ipynb notebook.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import train_test_split
import joblib
from pathlib import Path

class FantasyPointsPredictor:
    """Machine learning predictor for fantasy football points."""
    
    def __init__(self, model_type: str = "gradient_boost", enable_time_weighting: bool = True, weekly_updates: bool = True):
        """
        Initialize the predictor.
        
        Args:
            model_type: Type of model to use ('gradient_boost' or 'random_forest')
            enable_time_weighting: Whether to apply time-based weighting to training data
            weekly_updates: Whether to support weekly data integration for 2025
        """
        self.model_type = model_type
        self.model = None
        self.features = [
            'opponent_dvp_roll_5',
            'ewma3',
            'ewma5',
            'points_std_3',
            'points_std_5',
            'points_max_5',
            'points_min_5'
        ]
        # Add additional features for 2025 weekly updates
        if weekly_updates:
            self.features.extend([
                'play_ratio_rolling_3',
                'play_count_rolling_3'
            ])
        
        self.target = 'points'
        self.is_trained = False
        self.enable_time_weighting = enable_time_weighting
        self.weekly_updates = weekly_updates
        self.training_history = []  # Track training iterations for incremental learning
        self.current_season_data = {}  # Cache for weekly 2025 updates
        
    def calculate_time_weights(self, df_model_data: pd.DataFrame, decay_factor: float = 0.8) -> np.ndarray:
        """
        Calculate time-based weights for training data, giving more weight to recent seasons.
        
        Args:
            df_model_data: DataFrame with season information
            decay_factor: Exponential decay factor (0-1), higher = less decay
            
        Returns:
            Array of weights for each data point
        """
        if not self.enable_time_weighting:
            return np.ones(len(df_model_data))
            
        # Get unique seasons and sort them
        seasons = sorted(df_model_data['season'].unique())
        current_season = max(seasons)
        
        # Calculate weights based on how far back each season is
        season_weights = {}
        for season in seasons:
            years_back = current_season - season
            # More recent seasons get higher weights
            # 2024 gets weight 1.0, 2023 gets decay_factor, 2022 gets decay_factor^2, etc.
            season_weights[season] = decay_factor ** years_back
            
        # Apply weights to each row
        weights = df_model_data['season'].map(season_weights).values
        
        return weights
        
    def integrate_weekly_2025_data(self, game_points_df: pd.DataFrame, new_week_data: pd.DataFrame) -> pd.DataFrame:
        """
        Integrate new weekly 2025 data into the existing dataset.
        
        Args:
            game_points_df: Existing game points data
            new_week_data: New weekly data for 2025 season
            
        Returns:
            Updated DataFrame with new week integrated
        """
        if not self.weekly_updates:
            return game_points_df
            
        # Remove any existing data for this week to avoid duplicates
        new_week = new_week_data['week'].iloc[0] if len(new_week_data) > 0 else None
        if new_week is not None:
            mask = ~((game_points_df['season'] == 2025) & (game_points_df['week'] == new_week))
            game_points_df = game_points_df[mask]
            
        # Add new week data
        updated_df = pd.concat([game_points_df, new_week_data], ignore_index=True)
        
        # Cache the update
        if new_week is not None:
            self.current_season_data[new_week] = new_week_data.copy()
            
        return updated_df
        
    def prepare_data(self, game_points_df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame, np.ndarray]:
        """Prepare data for training/prediction with time weights."""
        df_model_data = game_points_df.fillna(0).copy()
        
        # Drop rows with missing target values
        df_model_data = df_model_data.dropna(subset=[self.target])
        
        # Ensure we have all required features
        available_features = [f for f in self.features if f in df_model_data.columns]
        if len(available_features) < len(self.features):
            missing_features = set(self.features) - set(available_features)
            print(f"Warning: Missing features {missing_features}, using available features: {available_features}")
            self.features = available_features
        
        X = df_model_data[self.features]
        y = df_model_data[self.target]
        
        # Calculate time-based weights
        sample_weights = self.calculate_time_weights(df_model_data)
        
        return X, y, df_model_data, sample_weights
        
    def train(self, game_points_df: pd.DataFrame, train_seasons: Optional[List[int]] = None, 
              incremental: bool = False, decay_factor: float = 0.8) -> Dict[str, Any]:
        """
        Train the ML model with time-based weighting and incremental learning support.
        
        Args:
            game_points_df: DataFrame with game points and features
            train_seasons: Seasons to use for training. If None, uses all available seasons for training
            incremental: Whether to use incremental learning (retrain with new data)
            decay_factor: Time decay factor for weighting (higher = less decay)
            
        Returns:
            Dictionary with training results and metrics
        """
        X, y, df_model_data, sample_weights = self.prepare_data(game_points_df)
        
        # Adaptive season selection based on available data
        available_seasons = sorted(df_model_data['season'].unique())
        current_year = max(available_seasons)
        
        if train_seasons is None:
            # Use all historical seasons except the most recent for testing (if it has data)
            if current_year >= 2025 and len(df_model_data[df_model_data['season'] == current_year]) > 100:
                # If 2025 has substantial data, use all previous seasons for training
                train_seasons = [s for s in available_seasons if s < current_year]
            else:
                # Otherwise, use all but 2024 for training if 2024 exists
                train_seasons = [s for s in available_seasons if s < 2024] if 2024 in available_seasons else available_seasons
        
        # Split data chronologically with time weighting
        train_mask = df_model_data['season'].isin(train_seasons)
        X_train = X[train_mask]
        y_train = y[train_mask]
        train_weights = sample_weights[train_mask]
        
        # Test on most recent available season with substantial data
        test_season = current_year if current_year not in train_seasons and len(df_model_data[df_model_data['season'] == current_year]) > 50 else 2024
        test_mask = df_model_data['season'] == test_season
        X_test = X[test_mask] 
        y_test = y[test_mask]
        
        if len(X_train) == 0:
            raise ValueError("No training data available")
            
        # Initialize or update model
        if not incremental or self.model is None:
            if self.model_type == "gradient_boost":
                self.model = GradientBoostingRegressor(
                    loss='absolute_error',
                    n_estimators=1000,
                    learning_rate=0.05,
                    max_depth=4,  # Slightly deeper for better 2025 adaptation
                    subsample=0.9,  # Higher subsample for stability
                    max_features=0.9,
                    random_state=42,
                    warm_start=True  # Enable incremental learning
                )
            else:  # random_forest
                self.model = RandomForestRegressor(
                    n_estimators=200,  # More trees for better performance
                    max_depth=12,
                    min_samples_split=5,
                    min_samples_leaf=2,
                    random_state=42,
                    n_jobs=-1,
                    warm_start=True  # Enable incremental learning
                )
        
        # Train model with time-based sample weights
        if incremental and hasattr(self.model, 'n_estimators'):
            # For incremental learning, add more estimators
            self.model.n_estimators += 100
            
        self.model.fit(X_train, y_train, sample_weight=train_weights if self.enable_time_weighting else None)
        self.is_trained = True
        
        # Track training iteration
        training_info = {
            'train_seasons': train_seasons,
            'test_season': test_season,
            'train_size': len(X_train),
            'incremental': incremental,
            'time_weighted': self.enable_time_weighting
        }
        self.training_history.append(training_info)
        
        # Evaluate model
        results = {
            "model_type": self.model_type, 
            "train_size": len(X_train),
            "train_seasons": train_seasons,
            "test_season": test_season,
            "time_weighting_enabled": self.enable_time_weighting,
            "weekly_updates_enabled": self.weekly_updates,
            "training_iteration": len(self.training_history)
        }
        
        if len(X_test) > 0:
            predictions = self.model.predict(X_test)
            rmse = np.sqrt(mean_squared_error(y_test, predictions))
            mae = np.mean(np.abs(y_test - predictions))
            
            results.update({
                "test_rmse": rmse,
                "test_mae": mae,
                "test_size": len(X_test),
                "mean_actual": float(y_test.mean()),
                "mean_predicted": float(predictions.mean()),
                "std_actual": float(y_test.std()),
                "std_predicted": float(predictions.std())
            })
            
        # Feature importance
        if hasattr(self.model, 'feature_importances_'):
            feature_importance = dict(zip(self.features, self.model.feature_importances_))
            results["feature_importance"] = feature_importance
            
        # Time weighting info
        if self.enable_time_weighting:
            season_weight_info = {}
            for season in available_seasons:
                years_back = current_year - season
                season_weight_info[str(season)] = decay_factor ** years_back
            results["season_weights"] = season_weight_info
            
        return results
    
    def retrain_with_weekly_data(self, game_points_df: pd.DataFrame, new_week_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Retrain the model incrementally with new weekly 2025 data.
        
        Args:
            game_points_df: Existing game points data
            new_week_data: New weekly data to incorporate
            
        Returns:
            Retraining results
        """
        if not self.weekly_updates:
            raise ValueError("Weekly updates not enabled. Initialize with weekly_updates=True")
            
        # Integrate new data
        updated_df = self.integrate_weekly_2025_data(game_points_df, new_week_data)
        
        # Retrain incrementally
        results = self.train(updated_df, incremental=True)
        results["new_week_integrated"] = new_week_data['week'].iloc[0] if len(new_week_data) > 0 else None
        results["total_2025_weeks"] = len(self.current_season_data)
        
        return results
        
    def predict(self, game_points_df: pd.DataFrame, season: int = 2025, week: int = 1) -> pd.DataFrame:
        """
        Make predictions for specified season and week with enhanced confidence intervals.
        
        Args:
            game_points_df: DataFrame with game points and features
            season: Season to predict for
            week: Week to predict for
            
        Returns:
            DataFrame with predictions and confidence intervals
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
            
        X, _, df_model_data, _ = self.prepare_data(game_points_df)
        
        # Filter for prediction week
        prediction_mask = (df_model_data['season'] == season) & (df_model_data['week'] == week)
        X_predict = X[prediction_mask]
        
        if len(X_predict) == 0:
            raise ValueError(f"No data available for season {season}, week {week}")
            
        # Make predictions
        predictions = self.model.predict(X_predict)
        
        # Create results dataframe
        result_columns = ['player_name', 'position', 'team', 'opponent']
        # Only use columns that exist in the dataframe
        available_columns = [col for col in result_columns if col in df_model_data.columns]
        prediction_df = df_model_data.loc[prediction_mask, available_columns].copy()
        prediction_df['predicted_points'] = predictions
        
        # Enhanced confidence intervals using model-specific methods
        if hasattr(self.model, 'estimators_') and self.model_type == "random_forest":
            # For Random Forest, use individual tree predictions for confidence
            tree_predictions = np.array([tree.predict(X_predict) for tree in self.model.estimators_])
            prediction_std = np.std(tree_predictions, axis=0)
        else:
            # For Gradient Boosting or fallback, use historical variance
            if len(self.training_history) > 0:
                # Use historical prediction variance as confidence measure
                historical_variance = np.var(predictions) if len(predictions) > 1 else 1.0
                prediction_std = np.sqrt(historical_variance)
            else:
                prediction_std = np.sqrt(np.var(predictions)) if len(predictions) > 1 else 1.0
        
        # Add confidence intervals (95% confidence)
        if isinstance(prediction_std, (int, float)):
            prediction_df['prediction_std'] = prediction_std
            prediction_df['prediction_lower'] = predictions - 1.96 * prediction_std
            prediction_df['prediction_upper'] = predictions + 1.96 * prediction_std
        else:
            prediction_df['prediction_std'] = prediction_std
            prediction_df['prediction_lower'] = predictions - 1.96 * prediction_std
            prediction_df['prediction_upper'] = predictions + 1.96 * prediction_std
        
        # Add prediction quality scores
        prediction_df['prediction_confidence'] = 1 / (1 + prediction_df['prediction_std'])
        
        # Add season and week info
        prediction_df['season'] = season
        prediction_df['week'] = week
        
        return prediction_df.sort_values('predicted_points', ascending=False).reset_index(drop=True)
        
    def get_top_players(self, predictions_df: pd.DataFrame, position: str = "ALL", top_n: int = 20) -> pd.DataFrame:
        """
        Get top predicted players by position.
        
        Args:
            predictions_df: DataFrame with predictions
            position: Position to filter by ("ALL" for all positions)  
            top_n: Number of top players to return
            
        Returns:
            DataFrame with top players
        """
        df_filtered = predictions_df.copy()
        
        if position != "ALL":
            df_filtered = df_filtered[df_filtered['position'] == position]
            
        return df_filtered.head(top_n)
        
    def analyze_player_consistency(self, game_points_df: pd.DataFrame, position: str = "ALL", min_games: int = 8) -> pd.DataFrame:
        """
        Analyze player consistency metrics.
        
        Args:
            game_points_df: DataFrame with historical game data
            position: Position to analyze
            min_games: Minimum games played filter
            
        Returns:
            DataFrame with consistency analysis
        """
        # Filter recent players who played minimum games
        recent_season = game_points_df['season'].max()
        recent_players = game_points_df[game_points_df['season'] == recent_season]['player_name'].unique()
        df_filtered = game_points_df[game_points_df['player_name'].isin(recent_players)]
        
        # Calculate games played
        games_played = df_filtered.groupby(['player_name', 'position'])['points'].count().reset_index()
        games_played = games_played.rename(columns={'points': 'games_played'})
        games_played = games_played[games_played['games_played'] >= min_games]
        
        # Calculate consistency metrics
        consistency = df_filtered.groupby(['player_name', 'position'])['points'].agg([
            'mean', 'std', 'min', 'max', 'count'
        ]).reset_index()
        
        consistency = consistency.rename(columns={
            'mean': 'avg_points',
            'std': 'volatility', 
            'min': 'floor',
            'max': 'ceiling',
            'count': 'games'
        })
        
        # Merge with games played filter
        consistency = consistency.merge(games_played[['player_name', 'position']], 
                                      on=['player_name', 'position'])
        
        # Calculate consistency score (higher is better)
        consistency['consistency_score'] = consistency['avg_points'] / (consistency['volatility'] + 0.1)
        
        if position != "ALL":
            consistency = consistency[consistency['position'] == position]
            
        return consistency.sort_values(['avg_points', 'consistency_score'], 
                                     ascending=[False, False]).reset_index(drop=True)
        
    def get_training_summary(self) -> Dict[str, Any]:
        """Get summary of training history and current model state."""
        summary = {
            'model_type': self.model_type,
            'is_trained': self.is_trained,
            'features': self.features,
            'time_weighting_enabled': self.enable_time_weighting,
            'weekly_updates_enabled': self.weekly_updates,
            'total_training_iterations': len(self.training_history),
            'current_season_weeks': len(self.current_season_data)
        }
        
        if len(self.training_history) > 0:
            latest_training = self.training_history[-1]
            summary.update({
                'latest_training': latest_training,
                'training_evolution': self.training_history
            })
            
        return summary
    
    def save_model(self, filepath: str):
        """Save trained model to disk with enhanced state information."""
        if not self.is_trained:
            raise ValueError("No trained model to save")
            
        model_data = {
            'model': self.model,
            'model_type': self.model_type,
            'features': self.features,
            'target': self.target,
            'enable_time_weighting': self.enable_time_weighting,
            'weekly_updates': self.weekly_updates,
            'training_history': self.training_history,
            'current_season_data': self.current_season_data,
            'version': '2.0'  # Version for backwards compatibility
        }
        joblib.dump(model_data, filepath)
        
    def load_model(self, filepath: str):
        """Load trained model from disk with backwards compatibility."""
        model_data = joblib.load(filepath)
        self.model = model_data['model']
        self.model_type = model_data['model_type'] 
        self.features = model_data['features']
        self.target = model_data['target']
        self.is_trained = True
        
        # Handle enhanced features if available (version 2.0+)
        if model_data.get('version', '1.0') >= '2.0':
            self.enable_time_weighting = model_data.get('enable_time_weighting', True)
            self.weekly_updates = model_data.get('weekly_updates', True)
            self.training_history = model_data.get('training_history', [])
            self.current_season_data = model_data.get('current_season_data', {})

class LineupOptimizer:
    """Optimize fantasy lineup based on predictions and constraints."""
    
    def __init__(self, positions_config: Optional[Dict] = None):
        """
        Initialize lineup optimizer.
        
        Args:
            positions_config: Dictionary defining lineup positions and constraints
        """
        # Default Yahoo fantasy lineup
        if positions_config is None:
            self.positions_config = {
                'QB': {'min': 1, 'max': 1},
                'RB': {'min': 1, 'max': 2}, 
                'WR': {'min': 1, 'max': 2},
                'TE': {'min': 1, 'max': 1},
                'K': {'min': 1, 'max': 1},
                'DEF': {'min': 1, 'max': 1},
                'FLEX': {'positions': ['RB', 'WR', 'TE'], 'count': 1},
                'total_starters': 9
            }
        else:
            self.positions_config = positions_config
            
    def optimize_lineup(self, predictions_df: pd.DataFrame, owned_players: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Optimize lineup using linear programming.
        
        Args:
            predictions_df: DataFrame with player predictions
            owned_players: List of owned player names (if None, uses all players)
            
        Returns:
            Dictionary with optimal lineup and details
        """
        try:
            import pulp
            from pulp import LpProblem, LpMaximize, LpVariable, lpSum, LpStatus, PULP_CBC_CMD
        except ImportError:
            raise ImportError("PuLP library required for lineup optimization. Install with: pip install pulp")
            
        # Filter to owned players if provided
        if owned_players:
            predictions_df = predictions_df[predictions_df['player_name'].isin(owned_players)]
            
        if len(predictions_df) == 0:
            raise ValueError("No players available for optimization")
            
        # Create optimization problem
        prob = LpProblem("FantasyFootballLineup", LpMaximize)
        
        # Decision variables
        players = predictions_df.index
        player_vars = LpVariable.dicts("player", players, cat='Binary')
        
        # Objective: maximize predicted points
        prob += lpSum([predictions_df.loc[i, 'predicted_points'] * player_vars[i] for i in players])
        
        # Position constraints
        for pos, config in self.positions_config.items():
            if pos == 'FLEX':
                # FLEX constraint (RB/WR/TE)
                flex_players = [i for i in players if predictions_df.loc[i, 'position'] in config['positions']]
                prob += lpSum([player_vars[i] for i in flex_players]) == config['count'], f"{pos}_Constraint"
            elif pos == 'total_starters':
                # Total lineup size
                prob += lpSum([player_vars[i] for i in players]) == config, "Total_Players_Constraint"
            else:
                # Regular position constraints
                pos_players = [i for i in players if predictions_df.loc[i, 'position'] == pos]
                if 'min' in config:
                    prob += lpSum([player_vars[i] for i in pos_players]) >= config['min'], f"Min_{pos}_Constraint"
                if 'max' in config:
                    prob += lpSum([player_vars[i] for i in pos_players]) <= config['max'], f"Max_{pos}_Constraint"
        
        # Solve optimization
        prob.solve(PULP_CBC_CMD(msg=0))
        
        if prob.status != 1:
            raise ValueError(f"Optimization failed with status: {LpStatus[prob.status]}")
            
        # Extract optimal lineup
        optimal_lineup = []
        total_points = 0
        
        for i in players:
            if player_vars[i].varValue == 1:
                player = predictions_df.loc[i]
                optimal_lineup.append({
                    'player_name': player['player_name'],
                    'position': player['position'],
                    'team': player['team'],
                    'opponent': player['opponent'], 
                    'predicted_points': player['predicted_points']
                })
                total_points += player['predicted_points']
                
        return {
            'lineup': optimal_lineup,
            'total_predicted_points': total_points,
            'status': 'optimal',
            'players_considered': len(predictions_df)
        }
        
    def validate_lineup(self, lineup: List[Dict]) -> Dict[str, Any]:
        """
        Validate that a lineup meets position requirements.
        
        Args:
            lineup: List of player dictionaries with position info
            
        Returns:
            Dictionary with validation results
        """
        position_counts = {}
        for player in lineup:
            pos = player['position']
            position_counts[pos] = position_counts.get(pos, 0) + 1
            
        validation_results = {
            'is_valid': True,
            'violations': [],
            'position_counts': position_counts,
            'total_players': len(lineup)
        }
        
        # Check position constraints
        for pos, config in self.positions_config.items():
            if pos in ['FLEX', 'total_starters']:
                continue
                
            count = position_counts.get(pos, 0)
            if 'min' in config and count < config['min']:
                validation_results['is_valid'] = False
                validation_results['violations'].append(f"Not enough {pos}: {count} < {config['min']}")
            if 'max' in config and count > config['max']:
                validation_results['is_valid'] = False  
                validation_results['violations'].append(f"Too many {pos}: {count} > {config['max']}")
                
        # Check total lineup size
        total_starters = self.positions_config.get('total_starters', 9)
        if len(lineup) != total_starters:
            validation_results['is_valid'] = False
            validation_results['violations'].append(f"Wrong lineup size: {len(lineup)} != {total_starters}")
            
        return validation_results