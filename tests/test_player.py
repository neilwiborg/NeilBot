from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

import discord

from neilbot.cogs.player import Player


class PlayYouTubeTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = Mock(voice_clients=[])
        self.player = Player(self.bot)
        self.ctx = Mock(defer=AsyncMock(), respond=AsyncMock())
        self.ctx.guild.id = 1
        self.channel = Mock(members=[], connect=AsyncMock())
        self.channel.name = "Lounge"
        self.ctx.guild.voice_channels = [self.channel]
        self.ctx.author = Mock(spec=discord.Member)
        self.ctx.author.voice.channel = self.channel
        self.ctx.voice_client = None
        self.downloader = self.enterContext(
            patch("neilbot.cogs.player.YouTubeDownloader", autospec=True)
        )

    def connect_bot(self):
        self.channel.members.append(self.bot.user)
        client = Mock(guild=self.ctx.guild, channel=self.channel)
        client.is_playing.return_value = False
        client.is_connected.return_value = True
        self.bot.voice_clients.append(client)
        self.ctx.voice_client = client
        return client

    async def play(self):
        await self.player.play_youtube_audio.callback(self.player, self.ctx, "query")

    async def check_rejected(self, message):
        await self.play()
        self.assertFalse(self.player._songQueue[1])
        self.ctx.respond.assert_awaited_once_with(message)

    async def test_requester_outside_voice(self):
        self.ctx.author.voice = None
        await self.check_rejected("Please join a voice channel first!")
        self.downloader.assert_not_called()

    async def test_requester_outside_voice_while_bot_connected(self):
        self.connect_bot().is_playing.return_value = True
        self.ctx.author.voice = None
        await self.check_rejected("Please join a voice channel first!")
        self.downloader.assert_not_called()

    async def test_failed_connection(self):
        self.channel.connect.side_effect = TimeoutError
        await self.check_rejected("Unable to connect to Lounge, please try again later")
        self.downloader.assert_not_called()

    async def test_requester_leaves_during_lookup(self):
        self.connect_bot().is_playing.return_value = True

        async def leave(query):
            self.ctx.author.voice = None
            return True

        self.downloader.return_value.validateAndStoreURLOrSearch.side_effect = leave
        await self.check_rejected("Please join a voice channel first!")

    async def test_bot_disconnects_during_lookup(self):
        client = self.connect_bot()
        client.is_playing.return_value = True

        async def disconnect(query):
            client.is_connected.return_value = False
            return True

        self.downloader.return_value.validateAndStoreURLOrSearch.side_effect = (
            disconnect
        )
        await self.check_rejected("Error: not connected to voice channel")

    async def test_already_playing(self):
        client = self.connect_bot()
        client.is_playing.return_value = True
        await self.play()

        self.channel.connect.assert_not_awaited()
        self.assertEqual(
            list(self.player._songQueue[1]), [self.downloader.return_value]
        )
        self.ctx.respond.assert_awaited_once_with("Song added to queue!")

    async def test_auto_join(self):
        self.channel.connect.side_effect = self.connect_bot
        with patch.object(self.player, "_playSongQueue") as start:
            await self.play()

        self.channel.connect.assert_awaited_once()
        start.assert_awaited_once_with(self.ctx, 1, self.ctx.voice_client)
        self.ctx.respond.assert_awaited_once_with("Starting to play queue...")
