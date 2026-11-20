from fractions import Fraction

import discord
from discord import ButtonStyle, Interaction
from discord.ext import commands
from discord.ui import Button, View, button

from spite_wise.token import TOKEN
from spite_wise.bot import MyBot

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

# class TestView(View):
#     @button(label="Meow", style=ButtonStyle.blurple)
#     async def meow(self, interaction: Interaction, _button: Button) -> bool:
#         await interaction.response.send_message("meow")
#         return True

# @command_tree.command(name="hello", description="A cute function to test if things work")
# async def hello_world(interaction: Interaction):
#     meow = discord.Object(interaction.user.id)
#     await interaction.response.send_message(f"Hello there! {interaction.user} {meow}")

# @command_tree.command(name="pay_me", description="function to check how upi payments work")
# async def pay_me(interaction: Interaction):
#     upi_id = "naveenraphael@sbi"
#     amount = 1000
#     await interaction.response.send_message(f"https://naveenupiredirect.netlify.app/?pa={upi_id}&am={amount}")
#     # await interaction.response.send_message(f"upi://pay?pa={upi_id}&am={amount}&")

# @command_tree.command(name="test_num", description="Function to check how the numbers be working")
# async def check_numbers(interaction: Interaction, test: float):
#     meow = Fraction(test)
#     await interaction.response.send_message(f"Hello there! {meow}")


bot.run(TOKEN)
