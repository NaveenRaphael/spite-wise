from dataclasses import dataclass
from fractions import Fraction

import discord
from discord import ButtonStyle, Interaction, app_commands
from discord.ext import commands
from discord.ui import ActionRow, Button, Modal, TextDisplay

from transactions import (
    MyMoney,
    MySQLServer,
    SplitTypeEnum,
    TotalSplitRecordSQL,
    calculate_split,
    default_split,
    money,
    parse_money,
    split_type_name,
)

# TODO: testing.db should be changed later!


@dataclass
class TotalSplitRecord:
    """
    Handles a reasonable datastructure for all the info we need in a split, prior inserting in the database
    """

    description: str
    one_who_paid: discord.Member | discord.User
    total_amount: MyMoney
    one_to_pay: list[discord.Member | discord.User]
    split_type: SplitTypeEnum
    split_variation: list[int | Fraction]

    def into_incomplete(self):
        return IncompleteTotalSplitRecord(
            description=self.description,
            one_to_pay=self.one_to_pay,
            one_who_paid=self.one_who_paid,
            total_amount=self.total_amount,
            split_variation=self.split_variation,
            split_type=self.split_type,
        )


@dataclass
class IncompleteTotalSplitRecord:
    description: str | None
    one_who_paid: discord.Member | discord.User | None
    total_amount: MyMoney | None
    one_to_pay: list[discord.Member | discord.User] | None
    split_type: SplitTypeEnum | None
    split_variation: list[int | Fraction] | None

    @classmethod
    def empty(cls):
        return IncompleteTotalSplitRecord(
            description=None,
            one_to_pay=None,
            one_who_paid=None,
            total_amount=None,
            split_type=None,
            split_variation=None,
        )


def into_complete(record: IncompleteTotalSplitRecord) -> TotalSplitRecord | None:
    if record.description is None:
        return None
    if record.one_who_paid is None:
        return None
    if record.total_amount is None:
        return None
    if record.one_to_pay is None:
        return None
    if record.split_type is None:
        return None
    if record.split_variation is None:
        return None
    return TotalSplitRecord(
        description=record.description,
        one_to_pay=record.one_to_pay,
        one_who_paid=record.one_who_paid,
        total_amount=record.total_amount,
        split_type=record.split_type,
        split_variation=record.split_variation,
    )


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

    @app_commands.command(name="new_split", description="Testing my version")
    async def new_split_slash(self, interaction: Interaction):
        await interaction.response.send_modal(
            NewSplitModal(
                self.sql_server, row_id=None, data=None, view_interaction=None
            )
        )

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


def new_split_info_container(data: IncompleteTotalSplitRecord) -> discord.ui.Container:
    if data.one_who_paid is None:
        payee = "Not yet filled"
    else:
        payee = data.one_who_paid.display_name

    if data.one_to_pay is None:
        payers = "Not yet filled"
    else:
        payers = ""
        for payer in data.one_to_pay:
            payers += payer.display_name + ", "
        if len(data.one_to_pay) == 0:
            payers = "There is nobody here..."

    if data.total_amount is None:
        amount = "0.00"
    else:
        amount = f"{data.total_amount:.2f}"

    if data.split_type is None:
        split_type = split_type_name(SplitTypeEnum.EQUAL)
    else:
        split_type = split_type_name(data.split_type)

    container = discord.ui.Container()
    container.add_item(
        discord.ui.TextDisplay("# New Split \n Summary of the split so far...")
    )
    container.add_item(discord.ui.Separator())
    container.add_item(
        discord.ui.TextDisplay(
            f"## Description: \n {data.description or 'Not yet filled'}"
        )
    )
    container.add_item(
        discord.ui.TextDisplay(
            f"**Payee**     :{payee}\n"
                    f"**Amount**    :{amount}\n"
                    f"**Split Type**:{split_type}\n"
        )
    )  # fmt: skip
    container.add_item(discord.ui.TextDisplay(f"**Payers**\n{payers}"))

    return container


class NewSplitView(discord.ui.LayoutView):
    def __init__(
        self,
        data: IncompleteTotalSplitRecord | None,
        sql_server: MySQLServer,
        row_id: int | None,
    ):
        super().__init__()
        self.data = data or IncompleteTotalSplitRecord.empty()
        self.sql_server = sql_server
        self.row_id = row_id

        edit_button = Button(label="Edit", style=ButtonStyle.green)
        edit_button.callback = self.edit

        next_button = Button(label="Next", style=ButtonStyle.primary)
        next_button.callback = self.next

        if (
            self.data.description is None
            or self.data.one_to_pay is None
            or self.data.one_who_paid is None
            or self.data.total_amount is None
        ):
            next_button.style = ButtonStyle.secondary
            next_button.disabled = True

        container = new_split_info_container(self.data)
        container.add_item(discord.ui.ActionRow(edit_button, next_button))
        self.add_item(container)

    async def edit(self, interaction: Interaction):
        await interaction.response.send_modal(
            NewSplitModal(self.sql_server, interaction.message, self.data, self.row_id)
        )

    async def next(self, interaction: Interaction):
        assert self.data.split_type is not None
        assert self.data.one_to_pay is not None
        if self.data.split_type == SplitTypeEnum.EQUAL:
            self.data.split_variation = [1 for _ in self.data.one_to_pay]
            if data := into_complete(self.data):
                await interaction.response.edit_message(
                    view=SplitConfirmationView(data=data, sql_server=self.sql_server, row_id=self.row_id)
                )
        await interaction.response.edit_message(
            view=SplitVariationView(self.data, self.sql_server, row_id=self.row_id)
        )


def check_if_valid_amount(s: str) -> MyMoney | None:
    if len(s) == 0:
        return
    for c in s:
        if c not in "1234567890.":
            return
    if "." in s and s.count(".") > 1:
        return
    return parse_money(s)


class NewSplitModal(discord.ui.Modal, title="Split"):
    def __init__(
        self,
        sql_server: MySQLServer,
        view_interaction: discord.Message | None,
        data: IncompleteTotalSplitRecord | None,
        row_id: int | None
    ):
        super().__init__()
        self.initial_message = view_interaction
        self.data = data or IncompleteTotalSplitRecord.empty()
        self.sql_server = sql_server
        self.row_id = row_id

        # Description
        desc = discord.ui.TextInput(default=self.data.description, required=True)
        self.add_item(discord.ui.Label(text="Description", component=desc))
        self.desc = desc

        # Payee
        if self.data.one_who_paid is None:
            payee = discord.ui.UserSelect(placeholder="Defaults to you")
        else:
            payee = discord.ui.UserSelect(default_values=[self.data.one_who_paid])
        self.add_item(discord.ui.Label(text="Who paid", component=payee))
        self.payee = payee

        if self.data.total_amount is None:
            t = ""
        else:
            t = f"{self.data.total_amount:.2f}"
        amount = discord.ui.TextInput(default=t, required=True)
        self.add_item(discord.ui.Label(text="Amount", component=amount))
        self.amount = amount

        # Payers
        if self.data.one_to_pay is None:
            payers = discord.ui.UserSelect(max_values=25, required=True)
        else:
            payers = discord.ui.UserSelect(
                default_values=self.data.one_to_pay,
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
            for i in range(1, len(SplitTypeEnum) + 1)
        ]
        split_type = discord.ui.Select(options=options, max_values=1, required=True)
        self.add_item(discord.ui.Label(text="Who will pay", component=split_type))
        self.split_type = split_type

    async def on_submit(self, interaction: Interaction):
        await interaction.response.defer(ephemeral=True)

        sanitised_desc = self.desc.value.strip()
        if len(sanitised_desc) > 0:
            self.data.description = sanitised_desc
        sanitised_amount = self.amount.value
        if sanitised_amount := check_if_valid_amount(sanitised_amount):
            self.data.total_amount = sanitised_amount

        payee = self.payee.values
        assert isinstance(interaction.user, discord.Member)
        if len(payee) == 0:
            # print("No User selected")
            p = interaction.user
        else:
            p = payee[0]
        self.data.one_who_paid = p

        payers = self.payers.values
        self.data.one_to_pay = payers

        split_type = SplitTypeEnum(int(self.split_type.values[0]))
        if self.data.split_type != split_type:
            self.data.split_type = split_type
            self.data.split_variation = None

        # embed = new_split_info_embed(self.data)
        view = NewSplitView(self.data, self.sql_server, row_id=self.row_id)

        if self.initial_message is None:
            await interaction.followup.send(view=view)
        else:
            await self.initial_message.edit(view=view)


class SplitVariationView(discord.ui.LayoutView):
    def __init__(self, data: IncompleteTotalSplitRecord, sql_server: MySQLServer, row_id: int | None):
        super().__init__()
        self.data = data
        self.sql_server = sql_server
        self.row_id = row_id

        assert self.data.one_to_pay is not None
        assert self.data.split_type is not None
        assert self.data.total_amount is not None

        container = discord.ui.Container()
        container.add_item(
            TextDisplay(
                 "# Splitting the Amount...\n"
                        f"Total Amount: {self.data.total_amount:.2f}"
            )
        )  # fmt: skip
        container.add_item(discord.ui.Separator())

        if self.data.split_variation is None:
            self.data.split_variation = default_split(
                self.data.split_type, len(self.data.one_to_pay)
            )

        temp_row = []
        for i, p in enumerate(self.data.one_to_pay):
            temp_row.append(SplitVariationButton(self.data, i, self.sql_server, row_id=self.row_id))
            if len(temp_row) == 5:
                container.add_item(ActionRow(*temp_row))
                temp_row = []

        if len(temp_row) > 0:
            container.add_item(ActionRow(*temp_row))

        previous = Button(label="Previous", style=ButtonStyle.primary)
        previous.callback = self.prev

        next_ = Button(label="Next", style=ButtonStyle.primary)
        next_.callback = self.next

        match self.data.split_type:
            case SplitTypeEnum.EQUAL | SplitTypeEnum.FLAT | SplitTypeEnum.SHARES:
                pass
            case SplitTypeEnum.PERCENT:
                if sum(self.data.split_variation) != 1:
                    next_.style = ButtonStyle.gray
                    next_.disabled = True
            case SplitTypeEnum.UNEQUAL:
                if sum(self.data.split_variation) != self.data.total_amount:
                    next_.style = ButtonStyle.gray
                    next_.disabled = True

        container.add_item(discord.ui.ActionRow(previous, next_))
        self.add_item(container)

    async def prev(self, interaction: Interaction):
        await interaction.response.edit_message(
            view=NewSplitView(self.data, self.sql_server, row_id = self.row_id)
        )

    async def next(self, interaction: Interaction):
        if data := into_complete(self.data):
            await interaction.response.edit_message(
                view=SplitConfirmationView(data, self.sql_server, row_id=self.row_id)
            )
        else:
            # unreachable?
            pass


class SplitVariationButton(discord.ui.Button):
    def __init__(
        self, data: IncompleteTotalSplitRecord, index: int, sql_server: MySQLServer, row_id: int |None
    ):
        assert data.one_to_pay is not None
        assert data.split_type is not None

        if data.split_variation is None:
            data.split_variation = default_split(data.split_type, len(data.one_to_pay))

        show_amount = data.split_variation[index]
        match data.split_type:
            case SplitTypeEnum.EQUAL:
                c = f"{show_amount:.2f}"
            case SplitTypeEnum.FLAT:
                c = f"+{show_amount:.2f}"
            case SplitTypeEnum.PERCENT:
                c = f"{show_amount * 100:.2f}%"
            case SplitTypeEnum.SHARES:
                c = f"{show_amount}"
            case SplitTypeEnum.UNEQUAL:
                c = f"{show_amount}"
        name = f"{data.one_to_pay[index].display_name}: {c}"
        super().__init__(label=name, style=ButtonStyle.secondary)

        self.data = data
        self.index = index
        self.sql_server = sql_server
        self.row_id = row_id

    async def callback(self, interaction: Interaction):
        assert interaction.message is not None
        await interaction.response.send_modal(
            SplitVariationEditModal(
                self.data,
                interaction.message,
                index=self.index,
                sql_server=self.sql_server,
                row_id=self.row_id
            )
        )


class SplitVariationEditModal(Modal, title="Modify"):
    def __init__(
        self,
        data: IncompleteTotalSplitRecord,
        message: discord.Message,
        index: int,
        sql_server: MySQLServer,
        row_id: None | int
    ):
        super().__init__()
        self.data = data
        self.index = index
        self.initial_message = message
        self.sql_server = sql_server
        self.row_id = row_id

        assert data.split_type is not None
        assert data.split_variation is not None
        assert data.one_to_pay is not None

        label = data.one_to_pay[index].display_name + "'s "
        # TODO: these words might have to be changed
        match data.split_type:
            case SplitTypeEnum.EQUAL:
                label += "contribution"
            case SplitTypeEnum.FLAT:
                label += "?"
            case SplitTypeEnum.PERCENT:
                label += "share"
            case SplitTypeEnum.SHARES:
                label += "share"
            case SplitTypeEnum.UNEQUAL:
                label += "contribution"
        component = discord.ui.TextInput(required=False)
        self.component = component
        self.add_item(
            discord.ui.Label(
                text=label,
                description="Leave empty if you want default values",
                component=component,
            )
        )

    async def on_submit(self, interaction: Interaction):
        await interaction.response.defer(ephemeral=True)
        assert self.data.split_type is not None
        assert self.data.total_amount is not None
        assert self.data.split_variation is not None
        var = check_if_valid_amount(self.component.value.strip())
        if var is None:
            total_amount = self.data.total_amount
            split_var = self.data.split_variation

            match self.data.split_type:
                case SplitTypeEnum.EQUAL:
                    var = total_amount / len(split_var)
                case SplitTypeEnum.FLAT:
                    var = money(0)
                case SplitTypeEnum.PERCENT:
                    short = split_var[: self.index] + split_var[self.index + 1 :]
                    var = money(1) - sum(short)
                case SplitTypeEnum.SHARES:
                    var = money(1)
                case SplitTypeEnum.UNEQUAL:
                    short = split_var[: self.index] + split_var[self.index + 1 :]
                    var = total_amount - sum(short)
        if self.data.split_type == SplitTypeEnum.PERCENT and var > 1:
            var = var / 100
        self.data.split_variation[self.index] = var
        view = SplitVariationView(self.data, self.sql_server, row_id=self.row_id)
        await self.initial_message.edit(view=view)


class SplitConfirmationView(discord.ui.LayoutView):
    def __init__(
        self, data: TotalSplitRecord, sql_server: MySQLServer, row_id: int | None
    ):
        super().__init__()
        self.data = data
        self.sql_server = sql_server
        self.row_id = row_id

        container = discord.ui.Container()
        split_amount = calculate_split(
            total_amount=data.total_amount,
            split_type=data.split_type,
            split_variation=data.split_variation,
        )
        text = ("# Summary\n"
            "## Description: \n"
            f"{self.data.description}\n"
            "## Payee: \n"
            f"{self.data.one_who_paid.display_name}\n"
            "## Total Amount: \n"
            f"{self.data.total_amount:.2f}\n"
            "## Split Type: \n"
            f"{split_type_name(self.data.split_type)}\n"
            "## Splits:\n"
        )  # fmt: skip
        for person, mini_amount in zip(self.data.one_to_pay, split_amount):
            text += f"{person.display_name:<15}: {mini_amount:.2f}\n"
        container.add_item(discord.ui.TextDisplay(text))

        previous_button = Button(label="Previous", style=ButtonStyle.primary)
        previous_button.callback = self.previous

        confirm_button = Button(label="Confirm", style=ButtonStyle.primary)
        confirm_button.callback = self.confirm

        container.add_item(discord.ui.ActionRow(previous_button, confirm_button))
        self.add_item(container)

    async def previous(self, interaction: Interaction):
        await interaction.response.edit_message(
            view=SplitVariationView(self.data.into_incomplete(), self.sql_server, row_id=self.row_id)
        )

    async def confirm(self, interaction: Interaction):
        await interaction.response.defer()

        if self.row_id is None:
            row_id = self.sql_server.insert_split(
                desc=self.data.description,
                payer=self.data.one_who_paid.id,
                list_of_payee=[p.id for p in self.data.one_to_pay],
                split_type=self.data.split_type,
                split_variation=self.data.split_variation,
                amount=self.data.total_amount,
            )
        else:
            self.sql_server.modify_split(
                desc=self.data.description,
                payer=self.data.one_who_paid.id,
                list_of_payee=[p.id for p in self.data.one_to_pay],
                split_type=self.data.split_type,
                split_variation=self.data.split_variation,
                amount=self.data.total_amount,
                row_id=self.row_id,
            )
            row_id = self.row_id

        uploaded_data = self.sql_server.fetch_split(row_id)
        await interaction.followup.send(view=FullSplitInfo(uploaded_data, False, row_id=row_id))


class FullSplitInfo(discord.ui.LayoutView):
    def __init__(self, data: TotalSplitRecordSQL, editable: bool, row_id:int):
        super().__init__()
        self.row_id = row_id

        container = discord.ui.Container()
        text = (
            "# Final Split Info\n"
            "## Description\n"
            f"{data.description}\n"
            "## Payee\n"
            f"@<{data.one_who_paid}>\n"
            "## Amount\n"
            f"{data.total_amount:.2f}\n"
            "## Split Type\n"
            f"{split_type_name(data.split_type)}\n"
            "## Resolved Splits\n"
        )
        amounts = calculate_split(
            total_amount=data.total_amount,
            split_type=data.split_type,
            split_variation=data.split_variation,
        )
        for payer, amount in zip(data.one_to_pay, amounts):
            text += f"<@{payer}>: {amount:.2f}\n"

        container.add_item(TextDisplay(text))

        if editable:
            edit_button = Button(label="Edit", style=ButtonStyle.danger)
            edit_button.callback = self.edit

            container.add_item(discord.ui.ActionRow(edit_button))

        self.add_item(container)

    async def edit(self, interaction: Interaction):
        # Not sure how to fix this at the moment
        pass
        # interaction.response.send_message(view=SplitConfirmationView(data=data, sql_server=self.sql_server, row_id=self.row_id))
                    
