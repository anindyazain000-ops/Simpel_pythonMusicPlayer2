
import asyncio
import os
from pathlib import Path
import time

from prompt_toolkit.application import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.containers import HSplit, VSplit, Window, WindowAlign
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.layout import Layout
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import Frame, ProgressBar

import pygame
from tinytag import TinyTag, TinyTagException


class MusicPlayer:
    """
    Handles the logic for music playback, track management, and state.
    """
    def __init__(self, music_dir="music"):
        # Initialize the pygame mixer, which is responsible fo-r all audio operations.
        pygame.mixer.init()
        # Store the path to the music directory.
        self.music_dir = Path(music_dir)
        # This list will hold the file paths of all found tracks.
        self.tracks = []
        # Index of the track that is currently playing or paused. -1 means nothing is playing.
        self.current_track_index = -1
        # State flags to keep track of playback status.
        self.is_playing = False
        self.is_paused = False
        # Set initial volume (0.0 to 1.0).
        self.volume = 0.8
        pygame.mixer.music.set_volume(self.volume)
        # Load tracks from the directory upon initialization.
        self.load_tracks()

    def load_tracks(self):
        """Loads music files from the specified directory."""
        # If the music directory doesn't exist, create it.
        if not self.music_dir.exists():
            self.music_dir.mkdir()
        
        # Define which file extensions we consider to be music files.
        supported_formats = [".mp3", ".ogg", ".wav"]
        # Use a list comprehension to find all files in the directory with a supported extension.
        # The list is sorted alphabetically by filename.
        self.tracks = sorted([
            p for p in self.music_dir.iterdir() if p.suffix.lower() in supported_formats
        ])

    def play(self, track_index=None):
        """Plays a track by index, or unpauses the current track."""
        # Do nothing if there are no tracks to play.
        if not self.tracks:
            return

        # If a specific track index is provided, update the current track.
        if track_index is not None:
            self.current_track_index = track_index

        # If the player is paused and no new track is selected, just unpause.
        if self.is_paused and track_index is None:
            pygame.mixer.music.unpause()
            self.is_paused = False
        else:
            # Otherwise, load and play the new track.
            track_to_play = self.tracks[self.current_track_index]
            pygame.mixer.music.load(track_to_play)
            pygame.mixer.music.play()
        
        self.is_playing = True

    def pause(self):
        """Toggles pause/unpause for the current track."""
        # Only do something if a track is actually playing.
        if self.is_playing:
            if self.is_paused:
                pygame.mixer.music.unpause()
                self.is_paused = False
            else:
                pygame.mixer.music.pause()
                self.is_paused = True

    def stop(self):
        """Stops music playback."""
        pygame.mixer.music.stop()
        self.is_playing = False
        self.is_paused = False

    def next_track(self):
        """Plays the next track in the list."""
        if not self.tracks:
            return
        # Use the modulo operator (%) to wrap around to the beginning of the list.
        # e.g., if there are 5 tracks, (4 + 1) % 5 = 0, going from the last to the first.
        self.current_track_index = (self.current_track_index + 1) % len(self.tracks)
        self.play(self.current_track_index)

    def prev_track(self):
        """Plays the previous track in the list."""
        if not self.tracks:
            return
        # The modulo operator also handles wrapping from the first track to the last.
        # e.g., (0 - 1 + 5) % 5 = 4, going from the first to the last.
        self.current_track_index = (self.current_track_index - 1 + len(self.tracks)) % len(self.tracks)
        self.play(self.current_track_index)

    def change_volume(self, delta):
        """Increases or decreases the volume."""
        # Clamp the volume between 0.0 and 1.0.
        self.volume = max(0.0, min(1.0, self.volume + delta))
        pygame.mixer.music.set_volume(self.volume)

    def get_current_track_metadata(self):
        """Retrieves metadata for the currently playing track."""
        # Return nothing if no track has been played yet or the track list is empty.
        if self.current_track_index == -1 or not self.tracks:
            return None
        try:
            # Use tinytag to read the metadata from the audio file.
            track_path = self.tracks[self.current_track_index]
            tag = TinyTag.get(track_path)
            # Return a dictionary of metadata. Use the 'or' operator to provide default
            # values (like the filename) if a tag is missing.
            return {
                "title": tag.title or track_path.name,
                "artist": tag.artist or "Unknown Artist",
                "album": tag.album or "Unknown Album",
                "duration": tag.duration or 0,
            }
        except TinyTagException:
            # If tinytag fails to read the file, return a dictionary with error info.
            return {
                "title": self.tracks[self.current_track_index].name,
                "artist": "Unknown Artist",
                "album": "Error reading metadata",
                "duration": 0,
            }

    def get_playback_position(self):
        """Gets the current playback time in seconds."""
        if self.is_playing:
            return pygame.mixer.music.get_pos() / 1000
        return 0


class MusicPlayerApp:
    """
    Encapsulates the entire TUI application, including state, layout, and key bindings.
    """
    def __init__(self, music_dir="music"):
        self.player = MusicPlayer(music_dir)
        self.selected_track_index = 0
        self.progress_bar = ProgressBar()
        self.app = self._create_application()

    def _get_track_list_text(self):
        """Generates the formatted text for the track list."""
        text = []
        if not self.player.tracks:
            text.append(("", "No music files found in 'music' directory."))
            return text

        for i, track in enumerate(self.player.tracks):
            is_selected = (i == self.selected_track_index)
            is_playing = (i == self.player.current_track_index and self.player.is_playing)

            style, prefix = "", "  "
            if is_playing:
                style, prefix = "class:track.playing", "▶ "
            elif is_selected:
                style, prefix = "class:track.selected", "→ "

            text.append((style, f"{prefix}{i+1}. {track.name}\n"))
        return text

    def _get_now_playing_text(self):
        """Generates the formatted text for the 'Now Playing' section."""
        metadata = self.player.get_current_track_metadata()
        if not metadata or not self.player.is_playing:
            return [("class:info.label", "Now Playing: "), ("", "Nothing")]

        return [
            ("class:info.label", "Title:  "), ("", f"{metadata['title']}\n"),
            ("class:info.label", "Artist: "), ("", f"{metadata['artist']}\n"),
            ("class:info.label", "Album:  "), ("", f"{metadata['album']}"),
        ]

    def _get_help_text(self):
        return "Controls: [p]lay/pause | [s]top | [n]ext | [b]ack | [+/-] volume | [q]uit"

    def _update_progress_bar_text(self):
        """Updates progress bar percentage and returns the time string."""
        metadata = self.player.get_current_track_metadata()
        if self.player.is_playing and metadata and metadata["duration"] > 0:
            position = self.player.get_playback_position()
            duration = metadata["duration"]
            self.progress_bar.percentage = int((position / duration) * 100)
            
            pos_str = time.strftime('%M:%S', time.gmtime(position))
            dur_str = time.strftime('%M:%S', time.gmtime(duration))
            return f" {pos_str} / {dur_str} "
        
        self.progress_bar.percentage = 0
        return " 00:00 / 00:00 "

    def _create_key_bindings(self):
        """Creates and returns the KeyBindings object."""
        kb = KeyBindings()

        @kb.add("q")
        def _(event):
            self.player.stop()
            event.app.exit()

        @kb.add("up")
        def _(event):
            if self.player.tracks:
                self.selected_track_index = (self.selected_track_index - 1 + len(self.player.tracks)) % len(self.player.tracks)

        @kb.add("down")
        def _(event):
            if self.player.tracks:
                self.selected_track_index = (self.selected_track_index + 1) % len(self.player.tracks)

        @kb.add("enter")
        def _(event):
            self.player.play(self.selected_track_index)

        @kb.add("p")
        def _(event): self.player.pause()

        @kb.add("s")
        def _(event): self.player.stop()

        @kb.add("n")
        def _(event): self.player.next_track()

        @kb.add("b")
        def _(event): self.player.prev_track()

        @kb.add("+")
        @kb.add("=")
        def _(event): self.player.change_volume(0.1)

        @kb.add("-")
        def _(event): self.player.change_volume(-0.1)

        return kb

    def _create_application(self):
        """Builds the prompt-toolkit Application object."""
        tracklist_window = Window(content=FormattedTextControl(self._get_track_list_text, focusable=True))
        now_playing_window = Window(content=FormattedTextControl(self._get_now_playing_text))
        help_window = Window(content=FormattedTextControl(self._get_help_text), align=WindowAlign.CENTER, height=1)
        progress_text_control = FormattedTextControl(self._update_progress_bar_text)

        root_container = HSplit([
            Frame(tracklist_window, title="Tracklist"),
            Frame(
                HSplit([
                    now_playing_window,
                    VSplit([
                        self.progress_bar,
                        Window(content=progress_text_control, width=17, align=WindowAlign.RIGHT),
                    ], height=1),
                ]),
                title="Playback"
            ),
            help_window,
        ])

        layout = Layout(root_container)
        kb = self._create_key_bindings()

        style = Style.from_dict({
            "track.selected": "bg:#333333 #ffffff",
            "track.playing":  "#00ff00 bold",
            "info.label":     "#00aa00",
        })

        return Application(
            layout=layout,
            key_bindings=kb,
            style=style,
            full_screen=True,
            mouse_support=True
        )

    async def _background_task(self):
        """A background task to handle track completion and UI updates."""
        while True:
            # Check if a song was playing but has now finished.
            if self.player.is_playing and not pygame.mixer.music.get_busy() and not self.player.is_paused:
                # If so, automatically play the next track.
                self.player.next_track()
            
            # Invalidate the app to force a redraw, updating the progress bar and time.
            self.app.invalidate()
            # Wait for a short period. This prevents the loop from using 100% CPU
            # and determines the refresh rate of the UI.
            await asyncio.sleep(0.5)

    async def run(self):
        """Run the main application loop."""
        # Start the background task.
        asyncio.create_task(self._background_task())
        # Run the prompt-toolkit application.
        await self.app.run_async()

async def main():
    """The main async function to run the application."""
    app = MusicPlayerApp()
    await app.run()

# This is the standard entry point for a Python script.
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, EOFError):
        print("Exiting player.")
    finally:
        # This `finally` block ensures that pygame is properly shut down
        # no matter how the application exits, preventing resource leaks.
        pygame.quit()