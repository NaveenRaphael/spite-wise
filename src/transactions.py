import sqlite3
from dataclasses import dataclass
from enum import Enum, auto
from fractions import Fraction

import pytest

"""

"""


type MyMoney = Fraction


def my_money_to_str(m: MyMoney):
    return f"{m.numerator}/{m.denominator}"


def bytes_to_money(s: bytes) -> MyMoney:
    return Fraction(s.decode())


sqlite3.register_adapter(Fraction, my_money_to_str)
sqlite3.register_converter("MONEY", bytes_to_money)


class SplitTypeEnum(Enum):
    EQUAL = (auto(),)
    UNEQUAL = (auto(),)
    PERCENT = (auto(),)
    SHARES = (auto(),)
    FLAT = (auto(),)


def split_type_to_str(s: SplitTypeEnum) -> str:
    return f"{s.value}"


def bytes_to_split_type(s: bytes) -> SplitTypeEnum:
    return SplitTypeEnum(int(s.decode()))


sqlite3.register_adapter(SplitTypeEnum, split_type_to_str)
sqlite3.register_converter("SPLIT", bytes_to_split_type)


def gcd_int(a, b) -> int:
    if b > a:
        a, b = b, a
    if a % b == 0:
        return b
    return gcd_int(b, a % b)


def gcd_int_list(val: list[int]) -> int:
    g = val[0]
    for v in val:
        g = gcd_int(v, g)
    return g


def lcm_int(a, b) -> int:
    return a * b / gcd_int(a, b)


def lcm_int_list(val: list[int]) -> int:
    g = val[0]
    for v in val:
        g = lcm_int(v, g)
    return g


def gcd(vals: list[Fraction]) -> Fraction:
    return Fraction(
        numerator=gcd_int_list([v.numerator for v in vals]),
        denominator=lcm_int_list([v.denominator for v in vals]),
    )


def reverse_calculate_split_variation(split_type: SplitTypeEnum, amounts: list[MyMoney]) -> list[MyMoney]:
    match split_type:
        case SplitTypeEnum.EQUAL:
            return []
        case SplitTypeEnum.FLAT:
            m = min(amounts)
            return [amount - m for amount in amounts]
        case SplitTypeEnum.PERCENT:
            total = sum(amounts)
            return [amount/total for amount in amounts]
        case SplitTypeEnum.SHARES:
            m = gcd(amounts)
            return [amount/m for amount in amounts]
        case SplitTypeEnum.UNEQUAL:
            return amounts

def calculate_split(
    total_amount: MyMoney, split_type: SplitTypeEnum, split_variation: list[Fraction|int]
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
        self._con.commit()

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
        print(result)

        cursor.execute(
            """
            SELECT AMOUNT FROM MINISPLIT
            INNER JOIN MEGASPLIT ON MEGASPLIT.SPLIT_ID = MINISPLIT.SPLIT_ID
            WHERE MINISPLIT.ONE_TO_PAY = ? AND MEGASPLIT.ONE_WHO_PAID = ?
            """,
            (user2, user1),
        )
        result2: list[MyMoney] = [i[0] for i in cursor.fetchall()]
        print(result2)
        return sum(result) - sum(result2)


# TODO: Write the rest of the tests
@pytest.fixture()
def db_test():
    yield MySQLServer("testing.db")
    import os
    os.remove("testing.db")

def test_db_equal(db_test: MySQLServer):
    db_test.insert_split(
        desc="Test 1",
        payer=1,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[],
        amount=Fraction(6000)
    )
    assert db_test.resolve_pair(1,2) == -1200

    db_test.insert_split(
        desc="Test 2",
        payer=1,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[],
        amount=Fraction(5000)
    )
    assert db_test.resolve_pair(1,2) == -2200

    db_test.insert_split(
        desc="Test 3",
        payer=2,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[],
        amount=Fraction(10000)
    )
    assert db_test.resolve_pair(1,2) == -200

def test_db_unequal(db_test: MySQLServer):
    db_test.insert_split(
        desc="Test 1",
        payer=1,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.UNEQUAL,
        split_variation=[1000, 2000, 1000, 1000, 1000],
        amount=Fraction(6000)
    )
    assert db_test.resolve_pair(1,2) == -2000

    db_test.insert_split(
        desc="Test 2",
        payer=1,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.UNEQUAL,
        split_variation=[1000, 1000, 1000, 1000, 1000],
        amount=Fraction(5000)
    )
    assert db_test.resolve_pair(1,2) == -3000

    db_test.insert_split(
        desc="Test 3",
        payer=2,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.UNEQUAL,
        split_variation=[4000, 1000, 1000, 1000, 1000],
        amount=Fraction(10000)
    )
    assert db_test.resolve_pair(1,2) == 1000
