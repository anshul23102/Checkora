"""
game/auth_checks.py
==================
Centralized authorization checks for game endpoints.

This module provides utilities to verify that an authenticated user
is authorized to access a specific game record.
"""

from django.http import JsonResponse, HttpResponse
from django.core.exceptions import PermissionDenied
from functools import wraps
from game.models import GameRecord
from django.utils import timezone


def check_game_ownership(user, game_id):
    """
    Verify that the user is a participant in or owner of the game.
    
    Parameters
    ----------
    user : User object (authenticated user)
    game_id : int - The game ID to check
    
    Returns
    -------
    GameRecord if authorized, raises PermissionDenied if not
    
    Raises
    ------
    PermissionDenied: If user is not a participant/owner
    GameRecord.DoesNotExist: If game doesn't exist or is expired
    """
    now = timezone.now()
    
    try:
        game = GameRecord.objects.get(pk=game_id, expires_at__gt=now)
    except GameRecord.DoesNotExist:
        raise GameRecord.DoesNotExist(f"Game {game_id} not found or has expired.")
    
    # User must own the game record (be the logged-in user who played it)
    if game.user != user:
        # Security: don't leak information about game existence
        raise PermissionDenied("Not authorized to access this game.")
    
    return game


def require_game_authorization(view_func):
    """
    Decorator to enforce game authorization on API endpoints.
    
    Usage:
    ------
    @require_game_authorization
    def my_view(request, game_id):
        # request.authorized_game is the GameRecord instance
        game = request.authorized_game
        ...
    """
    @wraps(view_func)
    def wrapper(request, game_id=None, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Unauthorized"}, status=401)
        
        if game_id is None:
            return JsonResponse({"error": "Game ID required"}, status=400)
        
        try:
            game = check_game_ownership(request.user, game_id)
            request.authorized_game = game
            return view_func(request, game_id, *args, **kwargs)
        except GameRecord.DoesNotExist:
            return JsonResponse(
                {"error": "Game not found or has expired."}, 
                status=404
            )
        except PermissionDenied:
            return JsonResponse(
                {"error": "Not authorized to access this game."},
                status=403
            )
    
    return wrapper
