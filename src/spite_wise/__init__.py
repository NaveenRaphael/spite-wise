import discord
from discord.ext import commands

from spite_wise.token import TOKEN

SERVER_ID = "823589317833523281"
SERVER_GUILD = discord.Object(id=SERVER_ID)

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
command_tree = bot.tree


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    command_tree.copy_global_to(guild=SERVER_GUILD)
    synced = await command_tree.sync(guild=SERVER_GUILD)
    print(f"Synced slash commands: {len(synced)}")


@command_tree.command(name="hello", description="A cute function to test if things work")
async def hello_world(interaction: discord.Interaction):
    await interaction.response.send_message("Hello there!")


bot.run(TOKEN)
