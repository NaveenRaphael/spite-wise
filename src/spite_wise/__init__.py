import discord

from spite_wise.bot import MyBot
from spite_wise.token import TOKEN

SERVER_ID = "823589317833523281"
SERVER_GUILD = discord.Object(id=SERVER_ID)

intents = discord.Intents.default()
intents.message_content = True

bot = MyBot(command_prefix="!", intents=intents)
command_tree = bot.tree


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    command_tree.copy_global_to(guild=SERVER_GUILD)
    synced = await command_tree.sync(guild=SERVER_GUILD)
    print(f"Synced slash commands: {len(synced)}")


bot.run(TOKEN)
