import sqlite3
from dataclasses import dataclass
from enum import Enum, auto
from fractions import Fraction

from misc import gcd

type MyMoney = Fraction


def money(a: float | Fraction) -> MyMoney:
    """
    A constructor for money (money laundering?!?)
    since MyMoney is a type alias, python didnt allow a normal constructor
    """
    return Fraction(a)


def parse_money(a: str) -> MyMoney:
    """
    The cooler constructor for Money
    """
    return Fraction(a)


def my_money_to_str(m: MyMoney):
    """
    This is to work with sql
    """
    return f"{m.numerator}/{m.denominator}"


def bytes_to_money(s: bytes) -> MyMoney:
    """
    This is to work with sql
    """
    return Fraction(s.decode())


sqlite3.register_adapter(Fraction, my_money_to_str)
sqlite3.register_converter("MONEY", bytes_to_money)


class SplitTypeEnum(Enum):
    EQUAL = auto()
    UNEQUAL = auto()
    PERCENT = auto()
    SHARES = auto()
    FLAT = auto()


def split_type_name(a: SplitTypeEnum) -> str:
    """
    Reasonable English names for the split types
    """
    match a:
        case SplitTypeEnum.EQUAL:
            return "Equal"
        case SplitTypeEnum.FLAT:
            return "Flat"
        case SplitTypeEnum.PERCENT:
            return "Percentage"
        case SplitTypeEnum.SHARES:
            return "Shares"
        case SplitTypeEnum.UNEQUAL:
            return "Unequal"


def split_type_to_str(s: SplitTypeEnum) -> str:
    """
    This is to work with sql
    """
    return f"{s.value}"


def bytes_to_split_type(s: bytes) -> SplitTypeEnum:
    """
    This is to work with sql
    """
    return SplitTypeEnum(int(s.decode()))


sqlite3.register_adapter(SplitTypeEnum, split_type_to_str)
sqlite3.register_converter("SPLIT", bytes_to_split_type)


def reverse_calculate_split_variation(
    split_type: SplitTypeEnum, amounts: list[MyMoney]
) -> list[int | Fraction]:
    """
    Generates split variation depending on the Split Type, and the list of individual amounts

    Actually, the math behind these initially seemed complicated, but it actually works pretty easily
    """
    match split_type:
        case SplitTypeEnum.EQUAL:
            # Unreachable? Who would call this here
            return []
        case SplitTypeEnum.FLAT:
            m = min(amounts)
            return [amount - m for amount in amounts]
        case SplitTypeEnum.PERCENT:
            total = sum(amounts)
            return [amount / total for amount in amounts]
        case SplitTypeEnum.SHARES:
            m = gcd(amounts)
            return [amount / m for amount in amounts]
        case SplitTypeEnum.UNEQUAL:
            return [am for am in amounts]  # To satisfy the type checker


def calculate_split(
    total_amount: MyMoney,
    split_type: SplitTypeEnum,
    split_variation: list[Fraction | int],
) -> list[MyMoney]:
    """
    When given an amount to split, it returns the correct amount per individual.
    It decides the number of individuals based on the length of split_variation.
    It assumes split_variation is correct.
    """
    match split_type:
        case SplitTypeEnum.EQUAL:
            return calculate_split(
                total_amount,
                SplitTypeEnum.SHARES,
                [Fraction(1) for _ in split_variation],
            )
        case SplitTypeEnum.PERCENT:
            return [total_amount * percent for percent in split_variation]
        case SplitTypeEnum.SHARES:
            total_split = sum(split_variation)
            return [(total_amount * split) / total_split for split in split_variation]
        case SplitTypeEnum.FLAT:
            merger = sum(split_variation)
            num = len(split_variation)
            return [
                (total_amount - merger) / num + individual
                for individual in split_variation
            ]
        case SplitTypeEnum.UNEQUAL:
            return [Fraction(a) for a in split_variation]


def default_split(s: SplitTypeEnum, l: int):
    """
    Generates the split variation for a default split. Needs the number of people
    """
    match s:
        case SplitTypeEnum.EQUAL:
            constant = 1
        case SplitTypeEnum.FLAT:
            constant = 0
        case SplitTypeEnum.PERCENT:
            constant = Fraction(1) / l
        case SplitTypeEnum.SHARES:
            constant = 1
        case SplitTypeEnum.UNEQUAL:
            constant = 0
    return [constant for _ in range(l)]


def final_amount(s: SplitTypeEnum, a: list[MyMoney], index: int, total: MyMoney):
    """
    Calculates what the amount of a[index] should be. Does not modify `a`
    """
    shortened = a[:index] + a[index + 1 :]
    match s:
        case SplitTypeEnum.EQUAL:
            return money(1)
        case SplitTypeEnum.FLAT:
            return money(0)
        case SplitTypeEnum.PERCENT:
            return money(1) - sum(shortened)
        case SplitTypeEnum.SHARES:
            return money(1)
        case SplitTypeEnum.UNEQUAL:
            return total - sum(shortened)


@dataclass
class MegaSplitRecord:
    split_id: int
    description: str
    one_who_paid: int
    split_type: SplitTypeEnum
    total_amount: MyMoney


@dataclass
class IndividualSplitRecord:
    split_id: int
    one_to_pay: int
    split_amount: MyMoney


@dataclass
class TotalSplitRecordSQL:
    description: str
    one_who_paid: int
    total_amount: MyMoney
    one_to_pay: list[int]
    split_type: SplitTypeEnum
    split_variation: list[int | Fraction]

    def to_small(self):
        return SmallSplitRecordSQL(
            description=self.description,
            one_who_paid= self.one_who_paid,
            total_amount=self.total_amount,
            split_type=self.split_type
        )


@dataclass
class SmallSplitRecordSQL:
    description: str
    one_who_paid: int
    total_amount: MyMoney
    split_type: SplitTypeEnum


class MySQLServer:
    def __init__(self, db: str):
        self._con = sqlite3.connect(
            db, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
        )
        cursor = self._con.cursor()
        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS MEGASPLIT(
                        SPLIT_ID INTEGER PRIMARY KEY,
                        DESCRIPTION TEXT NOT NULL,
                        ONE_WHO_PAID INTEGER NOT NULL,
                        SPLIT_TYPE SPLIT NOT NULL,
                        TOTAL_AMOUNT MONEY NOT NULL
                        )
                       """)
        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS MINISPLIT(
                        SPLIT_ID INTEGER NOT NULL,
                        ONE_TO_PAY INTEGER NOT NULL,
                        AMOUNT MONEY NOT NULL
                       )
                        """)
        cursor.execute("""
                       CREATE TABLE IF NOT EXISTS UPILIST(
                        ID INTEGER NOT NULL UNIQUE,
                        UPI_ID TEXT NOT NULL
                       )
                        """)
        self._con.commit()

    def insert_upi_id(self, id: int, upi: str):
        cursor = self._con.cursor()
        if self.get_upi_id(id) is None:
            cursor.execute("INSERT INTO UPILIST (ID, UPI_ID) VALUES (?, ?)", (id, upi))
        else:
            cursor.execute("UPDATE UPILIST SET UPI_ID = ? WHERE ID = ?", (upi, id))
        self._con.commit()

    def get_upi_id(self, id: int) -> str | None:
        cursor = self._con.cursor()
        cursor.execute("SELECT UPI_ID FROM UPILIST WHERE ID = ?", (id,))
        if result := cursor.fetchone():
            return result[0]

    def fetch_split(self, row_id: int):
        cursor = self._con.cursor()
        cursor.execute(
            "SELECT DESCRIPTION, ONE_WHO_PAID, SPLIT_TYPE, TOTAL_AMOUNT FROM MEGASPLIT WHERE SPLIT_ID = ?",
            (row_id,),
        )
        description, one_who_paid, split_type, total_amount = cursor.fetchone()
        cursor.execute(
            "SELECT ONE_TO_PAY, AMOUNT FROM MINISPLIT WHERE SPLIT_ID = ?",
            (row_id,),
        )
        minis = cursor.fetchall()
        one_to_pay = [row[0] for row in minis]
        amounts = [row[1] for row in minis]
        split_variation = reverse_calculate_split_variation(split_type, amounts)
        return TotalSplitRecordSQL(
            description,
            one_who_paid,
            total_amount,
            one_to_pay,
            split_type,
            split_variation,
        )

    def get_short_split(self, row_id: int):
        cursor = self._con.cursor()
        cursor.execute(
            "SELECT DESCRIPTION, ONE_WHO_PAID, SPLIT_TYPE, TOTAL_AMOUNT FROM MEGASPLIT WHERE SPLIT_ID = ?",
            (row_id,),
        )
        description, one_who_paid, split_type, total_amount = cursor.fetchone()
        return SmallSplitRecordSQL(
            description,
            one_who_paid,
            total_amount,
            split_type,
        )

    def insert_split(
        self,
        desc: str,
        payer: int,
        list_of_payee: list[int],
        split_type: SplitTypeEnum,
        split_variation: list[Fraction | int],
        amount: MyMoney,
    ):
        """
        This function inserts rows into all the required tables for a new split
        Please note the data inserted has to be sanitised.
        If the number of elements in split_variation is not the same as list_of_payee, split_variation is replaced by a list of 1

        """
        cursor = self._con.cursor()
        cursor.execute(
            "INSERT INTO MEGASPLIT (DESCRIPTION, ONE_WHO_PAID, SPLIT_TYPE, TOTAL_AMOUNT) VALUES (?, ?, ?, ?) RETURNING SPLIT_ID",
            (desc, payer, split_type, amount),
        )
        row_id: int = cursor.fetchone()[0]
        if len(split_variation) != len(list_of_payee):
            split_variation = [Fraction(1) for _ in list_of_payee]
        # print(f"Inserted {desc} at row {row_id}")

        split_amount = calculate_split(amount, split_type, split_variation)
        for payee, ind_amount in zip(list_of_payee, split_amount):
            # This sounds stupid, but it is better to keep "paying yourself". Otherwise, I will need to calculate the full amount; and this is not doable, without information about the split_variation
            # # This is a trivial transaction, obviously I do not have to pay myself
            # if payee == payer:
            #     continue
            cursor.execute(
                "INSERT INTO MINISPLIT (SPLIT_ID, ONE_TO_PAY, AMOUNT) VALUES (?, ?, ?)",
                (row_id, payee, ind_amount),
            )
        self._con.commit()
        return row_id

    def direct_payment(self, payer: int, payee:int, amount: MyMoney, description: str | None = None):
        """
        Helper function for a quick payment
        """
        self.insert_split(
            desc=description or "RESOLUTION",
            payer=payer,
            list_of_payee=[payee],
            split_type=SplitTypeEnum.EQUAL,
            split_variation=[1],
            amount=amount
        )

    def get_all(self)->list[TotalSplitRecordSQL]:
        """
        Gets all the splits entered so far.

        I wondered a lot about performance, actually, and i realised since im coding in python thats not reallllly a point of consideration.

        Ideally, I would have specific SQL queries for each thing i want from the database. But for the time being, this function gives me something I can filter in normal python. 

        """
        cursor = self._con.cursor()

        cursor.execute("SELECT COUNT(SPLIT_ID) FROM MEGASPLIT")

        num:int = cursor.fetchone()[0]

        all_val = []
        while num>0:
            val = self.fetch_split(num)
            all_val.append(val)
            num += 1
        return all_val

    def resolve_pair(self, user1: int, user2: int):
        cursor = self._con.cursor()
        # calculate how much user1 owes user2
        cursor.execute(
            """
            SELECT AMOUNT FROM MINISPLIT
            INNER JOIN MEGASPLIT ON MEGASPLIT.SPLIT_ID = MINISPLIT.SPLIT_ID
            WHERE MINISPLIT.ONE_TO_PAY = ? AND MEGASPLIT.ONE_WHO_PAID = ?
            """,
            (user1, user2),
        )
        result: list[MyMoney] = [i[0] for i in cursor.fetchall()]
        # print(result)

        cursor.execute(
            """
            SELECT AMOUNT FROM MINISPLIT
            INNER JOIN MEGASPLIT ON MEGASPLIT.SPLIT_ID = MINISPLIT.SPLIT_ID
            WHERE MINISPLIT.ONE_TO_PAY = ? AND MEGASPLIT.ONE_WHO_PAID = ?
            """,
            (user2, user1),
        )
        result2: list[MyMoney] = [i[0] for i in cursor.fetchall()]
        # print(result2)
        return sum(result) - sum(result2)

    def modify_split(
        self,
        row_id: int,
        desc: str,
        payer: int,
        list_of_payee: list[int],
        split_type: SplitTypeEnum,
        split_variation: list[Fraction | int],
        amount: MyMoney,
    ):
        cursor = self._con.cursor()

        cursor.execute(
            "UPDATE MEGASPLIT SET DESCRIPTION = ?, ONE_WHO_PAID = ?, SPLIT_TYPE = ?, TOTAL_AMOUNT = ? WHERE SPLIT_ID = ?",
            (desc, payer, split_type, amount, row_id),
        )

        cursor.execute("DELETE FROM MINISPLIT WHERE SPLIT_ID = ?", (row_id,))

        split_amount = calculate_split(amount, split_type, split_variation)
        for payee, ind_amount in zip(list_of_payee, split_amount):
            # See insert split
            cursor.execute(
                "INSERT INTO MINISPLIT (SPLIT_ID, ONE_TO_PAY, AMOUNT) VALUES (?, ?, ?)",
                (row_id, payee, ind_amount),
            )
        self._con.commit()
