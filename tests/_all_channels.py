"""Imported by the tests of the publishing and reel mechanics: they were written when every channel was on, so they run with every channel on. The switches have their own test (channels_test.py)."""
from src import channels

channels.paused = lambda brand, platform: False
channels.feed_posts = lambda brand: True
channels.second_reel = lambda brand: True
channels.reel_day = lambda brand, day=None: True
ALL_ON = True
