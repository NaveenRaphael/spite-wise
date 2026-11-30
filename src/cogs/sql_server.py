import discord
from discord import ButtonStyle, Interaction, app_commands
from discord.ext import commands
from discord.ui import Button, Modal, View, button

from transactions import (
    IncompleteTotalSplitRecord,
    MyMoney,
    MySQLServer,
    SplitTypeEnum,
    money,
    parse_money,
    split_type_name,
)

# TODO: testing.db should be changed later!


class MyCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        super().__init__()
        self.bot = bot
        self.sql_server = MySQLServer("testing.db")

    @app_commands.command(name="meow", description="First meow!")
    async def meow(self, interaction: Interaction):
        await interaction.response.send_message("Meow!")

    @app_commands.command(name="add_upi", description="In order to settle transactions")
    @app_commands.describe(upi_id="UPI id")
    async def add_upi(self, interaction: Interaction, upi_id: str):
        await interaction.response.defer(ephemeral=True)
        self.sql_server.insert_upi_id(interaction.user.id, upi_id)
        await interaction.followup.send(f"Updated UPI id: {upi_id}", ephemeral=True)

    @app_commands.command(name="print_my_upi", description="print your UPI ID")
    async def get_my_upi(
        self,
        interaction: Interaction,
    ):
        await interaction.response.defer()
        upi_id = self.sql_server.get_upi_id(interaction.user.id)
        if upi_id is None:
            await interaction.followup.send("You have not set your UPI id!")
        else:
            await interaction.followup.send(f"Your UPI ID is {upi_id}")

    @app_commands.command(name="print_friend_upi", description="print friends UPI ID")
    async def get_upi(self, interaction: Interaction, friend: discord.Member):
        await interaction.response.defer()
        upi_id = self.sql_server.get_upi_id(friend.id)
        if upi_id is None:
            await interaction.followup.send(f"{friend} has not set their UPI id!")
        else:
            await interaction.followup.send(f"{friend}'s UPI ID is {upi_id}")

    @app_commands.command(name="testmodal", description="Testing my version")
    async def test_modal(self, interaction: Interaction):
        await interaction.response.send_modal(ExpenseAdderModalPage0())

    @app_commands.command(
        name="add_split",
        description="Add an equal split. The one who paid is  part of the split. Use the other function for better splits",
    )
    @app_commands.describe(
        desc="Description of Transaction",
        amount="How much to split",
        payee_1="People who paid",
    )
    async def add_split(
        self,
        interaction: Interaction,
        desc: str,
        amount: float,
        payee_1: discord.Member,
        payee_2: discord.Member | None,
        payee_3: discord.Member | None,
        payee_4: discord.Member | None,
        payee_5: discord.Member | None,
    ):
        """
        This is the first add_split function added, for a few purposes.
            - How do I modularise my code better
            - Is it possible to reasonably make a slash command for making a split?
            - How do I write the interaction in a simple way
        After I am done, I have learnt the following.
            - Using cogs is simple, and actually, I technically only need one cog for my purpose actually
            - This function will be deprecated soon. The slash command method for adding a split is the ugliest thing; I cannot make lists easily, and there are a few caveats.

        """
        await interaction.response.defer(ephemeral=True)
        amount_money = parse_money(f"{amount:.2}")
        all_payee = (payee_1, payee_2, payee_3, payee_4, payee_5)
        all_payee = [p for p in all_payee if p is not None] + [interaction.user]
        self.sql_server.insert_split(
            desc=desc,
            payer=interaction.user.id,
            list_of_payee=[p.id for p in all_payee],
            split_type=SplitTypeEnum.EQUAL,
            split_variation=[],
            amount=amount_money,
        )
        await interaction.followup.send("Added split!", ephemeral=True)

    @app_commands.command(
        name="resolve_with",
        description="Resolve the payments and the splits made so far",
    )
    @app_commands.describe(to_pay="Who you want to check with")
    async def pay_individual(self, interaction: Interaction, to_pay: discord.Member):
        await interaction.response.defer(ephemeral=True)
        to_pay_id = self.sql_server.get_upi_id(to_pay.id)
        amount = self.sql_server.resolve_pair(interaction.user.id, to_pay.id)
        text = ""
        if amount == 0:
            text = "Neither of you owe each other"
        if amount > 0:
            text = f"You owe them {amount}. "
            if to_pay_id is None:
                text += f" But {to_pay} has not yet updated their UPI ID"
            else:
                text += f"You can click the following link to open a UPI app https://naveenupiredirect.netlify.app/?pa={to_pay_id}&am={amount}"
        if amount < 0:
            text += f"They owe you {amount}!"
        await interaction.followup.send(text)


async def setup(bot: commands.Bot):
    await bot.add_cog(MyCog(bot))


class ExpenseAdderView(discord.ui.View):
    def __init__(self):
        super().__init__()
        self.page = 0
        self.data = IncompleteTotalSplitRecord.empty()


def page_0_embed(data: IncompleteTotalSplitRecord) -> discord.Embed:
    if data.one_who_paid is None:
        payee = "Not yet filled"
    else:
        payee = f"<@{data.one_who_paid}>"

    if data.one_to_pay is None:
        payers = "Not yet filled"
    else:
        payers = ""
        for payer in data.one_to_pay:
            payers += f"[<@{payer}>]"
        if len(data.one_to_pay) == 0:
            payers = "There is nobody here..."

    if data.split_type is None:
        split_type = split_type_name(SplitTypeEnum.EQUAL)
    else:
        split_type = split_type_name(data.split_type)

    embed = (
        discord.Embed(title="New Split", description="Summary of the split so far")
        .add_field(name="Description", value=(data.description or "Not yet filled..."), inline=False)
        .add_field(name="Payee", value=payee)
        .add_field(name="Split Type", value=split_type)
        .add_field(name="Payers", value=payers, inline=False)
    )

    return embed


class ExpenseAdderViewPage0(discord.ui.View):
    def __init__(self, data: IncompleteTotalSplitRecord | None):
        super().__init__()
        self.data = data or IncompleteTotalSplitRecord.empty()
        if (
            self.data.description is None
            or self.data.one_to_pay is None
            or self.data.one_who_paid is None
        ):
            self.next.style = ButtonStyle.secondary
            self.next.disabled = True

    @button(label="Next", style=ButtonStyle.primary)
    async def next(self, interaction: Interaction, button_: Button):
        pass

    @button(label="Edit", style=ButtonStyle.green)
    async def edit(self, interaction: Interaction, button_: Button):
        await interaction.response.send_modal(
            ExpenseAdderModalPage0(interaction.message, self.data)
        )

class ExpenseAdderModalPage0(discord.ui.Modal, title="Split"):
    def __init__(self, view_interaction: discord.Message | None = None,data: IncompleteTotalSplitRecord | None = None):
        super().__init__()
        self.initial_message = view_interaction
        self.data = data or IncompleteTotalSplitRecord.empty()

        # Description
        desc = discord.ui.TextInput(
            default=self.data.description, required=True
        )
        self.add_item(discord.ui.Label(text="Description", component=desc))
        self.desc = desc

        # Payee
        if self.data.one_who_paid is None:
            payee = discord.ui.UserSelect(placeholder="Defaults to you")
        else:
            payee = discord.ui.UserSelect(
                default_values=[discord.Object(self.data.one_who_paid)]
            )
        self.add_item(discord.ui.Label(text="Who paid", component=payee))
        self.payee = payee

        # Payers
        if self.data.one_to_pay is None:
            payers = discord.ui.UserSelect(max_values=25, required=True)
        else:
            payers = discord.ui.UserSelect(
                default_values=[discord.Object(p) for p in self.data.one_to_pay],
                max_values=25,
                required=True,
            )
        self.add_item(discord.ui.Label(text="Who will pay", component=payers))
        self.payers = payers

        # Split
        split = self.data.split_type or SplitTypeEnum.EQUAL
        options = [
            discord.SelectOption(
                label=split_type_name(SplitTypeEnum(i)),
                value=f"{i}",
                default=(SplitTypeEnum(i) == split),
            )
            for i in range(1, len(SplitTypeEnum)+1)
        ]
        split_type = discord.ui.Select(options=options, max_values=1, required=True)
        self.add_item(discord.ui.Label(text="Who will pay", component=split_type))
        self.split_type = split_type

    async def on_submit(self, interaction: Interaction):
        await interaction.response.defer(ephemeral=True)

        sanitised_desc = self.desc.value.strip()
        if len(sanitised_desc) >0:
            self.data.description = sanitised_desc
        payee = self.payee.values
        if len(payee) == 0:
            # print("No User selected")
            p = interaction.user
        else:
            p = payee[0]
        self.data.one_who_paid = p.id

        payers = self.payers.values
        self.data.one_to_pay = [p.id for p in payers]

        split_type = SplitTypeEnum(int(self.split_type.values[0]))
        self.data.split_type = split_type

        if self.initial_message is None:
            await interaction.followup.send(
                embed=page_0_embed(self.data), view=ExpenseAdderViewPage0(self.data)
            )
        else:
            await self.initial_message.edit(
                embed=page_0_embed(self.data), view=ExpenseAdderViewPage0(self.data)
            )
