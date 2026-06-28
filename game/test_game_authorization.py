"""
game/test_game_authorization.py
==============================
Tests for game endpoint authorization checks.
Ensures that only game owners can access their game data.
"""

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from game.models import GameRecord
from game.auth_checks import check_game_ownership
from django.core.exceptions import PermissionDenied
import json


class GameAuthorizationTestCase(TestCase):
    """Tests for game endpoint authorization."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
        
        # Create test users
        self.user_a = User.objects.create_user(
            username='user_a',
            email='user_a@example.com',
            password='testpass123'
        )
        self.user_b = User.objects.create_user(
            username='user_b',
            email='user_b@example.com',
            password='testpass123'
        )
        
        # Create test game owned by user_a
        self.game_a = GameRecord.objects.create(
            user=self.user_a,
            session_key='session_a',
            white_label='User A',
            black_label='AI',
            result='1-0',
            termination='checkmate',
            pgn='[Event "Test"] [White "User A"] [Black "AI"] 1. e4 e5 2. Nf3 Nc6',
            expires_at=timezone.now() + timedelta(days=30)
        )
        
        # Create test game owned by user_b
        self.game_b = GameRecord.objects.create(
            user=self.user_b,
            session_key='session_b',
            white_label='User B',
            black_label='AI',
            result='0-1',
            termination='resignation',
            pgn='[Event "Test2"] [White "User B"] [Black "AI"] 1. d4 d5',
            expires_at=timezone.now() + timedelta(days=30)
        )
        
        # Create expired game
        self.game_expired = GameRecord.objects.create(
            user=self.user_a,
            session_key='session_expired',
            white_label='User A',
            black_label='AI',
            result='1-0',
            termination='checkmate',
            pgn='[Event "Expired"] 1. e4',
            expires_at=timezone.now() - timedelta(days=1)
        )
    
    def test_owner_can_access_own_game(self):
        """Test that game owner can access their own game PGN."""
        self.client.login(username='user_a', password='testpass123')
        response = self.client.get(f'/api/history/{self.game_a.id}/pgn/')
        
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertIn('pgn', data)
        self.assertIn('[Event "Test"]', data['pgn'])
    
    def test_non_owner_cannot_access_others_game(self):
        """Test that non-owner cannot access another user's game."""
        self.client.login(username='user_b', password='testpass123')
        response = self.client.get(f'/api/history/{self.game_a.id}/pgn/')
        
        # Should return 403 Forbidden
        self.assertEqual(response.status_code, 403)
        data = json.loads(response.content)
        self.assertIn('error', data)
    
    def test_unauthenticated_cannot_access_game(self):
        """Test that unauthenticated users cannot access any game."""
        response = self.client.get(f'/api/history/{self.game_a.id}/pgn/')
        
        # Should return 401 Unauthorized
        self.assertEqual(response.status_code, 401)
    
    def test_expired_game_not_accessible(self):
        """Test that expired games are not accessible."""
        self.client.login(username='user_a', password='testpass123')
        response = self.client.get(f'/api/history/{self.game_expired.id}/pgn/')
        
        # Should return 404 Not Found
        self.assertEqual(response.status_code, 404)
    
    def test_nonexistent_game_returns_404(self):
        """Test that non-existent game IDs return 404."""
        self.client.login(username='user_a', password='testpass123')
        response = self.client.get('/api/history/99999/pgn/')
        
        self.assertEqual(response.status_code, 404)
    
    def test_download_endpoint_requires_ownership(self):
        """Test that download endpoint also requires ownership."""
        self.client.login(username='user_b', password='testpass123')
        response = self.client.get(f'/api/history/{self.game_a.id}/download/')
        
        # Should return 403 Forbidden
        self.assertEqual(response.status_code, 403)
    
    def test_owner_can_download_own_game(self):
        """Test that owner can download their game."""
        self.client.login(username='user_a', password='testpass123')
        response = self.client.get(f'/api/history/{self.game_a.id}/download/')
        
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/x-chess-pgn')
        self.assertIn('Content-Disposition', response)
    
    def test_check_game_ownership_utility(self):
        """Test the check_game_ownership utility function."""
        # Owner should pass check
        game = check_game_ownership(self.user_a, self.game_a.id)
        self.assertEqual(game.id, self.game_a.id)
        
        # Non-owner should raise PermissionDenied
        with self.assertRaises(PermissionDenied):
            check_game_ownership(self.user_b, self.game_a.id)
        
        # Expired game should raise GameRecord.DoesNotExist
        with self.assertRaises(GameRecord.DoesNotExist):
            check_game_ownership(self.user_a, self.game_expired.id)


class GameAuthorizationEdgeCasesTestCase(TestCase):
    """Tests for edge cases in authorization."""
    
    def setUp(self):
        """Set up test data."""
        self.client = Client()
        self.user = User.objects.create_user(
            username='test_user',
            email='test@example.com',
            password='testpass123'
        )
    
    def test_malformed_game_id(self):
        """Test that malformed game IDs are handled properly."""
        self.client.login(username='test_user', password='testpass123')
        # Non-integer game ID should result in 404 or 400
        response = self.client.get('/api/history/invalid/pgn/')
        self.assertIn(response.status_code, [400, 404])
    
    def test_negative_game_id(self):
        """Test that negative game IDs don't cause issues."""
        self.client.login(username='test_user', password='testpass123')
        response = self.client.get('/api/history/-1/pgn/')
        self.assertEqual(response.status_code, 404)
    
    def test_zero_game_id(self):
        """Test that game ID 0 returns 404."""
        self.client.login(username='test_user', password='testpass123')
        response = self.client.get('/api/history/0/pgn/')
        self.assertEqual(response.status_code, 404)


if __name__ == '__main__':
    import unittest
    unittest.main()
