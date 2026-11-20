# import discord
# from discord import ButtonStyle, Interaction
from discord.ext import commands

# from discord.ui import Button, View, button

class MyBot(commands.Bot):
    async def setup_hook(self):
        # self.load_extension()
        await self.load_extension("cogs.sql_server")
        # print("meow")
