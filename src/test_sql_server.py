# TODO: Write the rest of the tests
from fractions import Fraction

import pytest

from transactions import MySQLServer, SplitTypeEnum, TotalSplitRecordSQL, calculate_split, money


@pytest.fixture()
def db_test():
    yield MySQLServer("testing_transaction.db")
    import os
    os.remove("testing_transaction.db")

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

def test_db_upi_id(db_test: MySQLServer):
    assert db_test.get_upi_id(1) is None
    db_test.insert_upi_id(1, "meow")
    assert db_test.get_upi_id(1) == "meow"
    assert db_test.get_upi_id(2) is None

    db_test.insert_upi_id(1, "woof")
    assert db_test.get_upi_id(1) == "woof"
    assert db_test.get_upi_id(2) is None


def test_db_share(db_test: MySQLServer):
    db_test.insert_split(
        desc="Test 1",
        payer=1,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.SHARES,
        split_variation=[1, 2, 1, 1, 1,],
        amount=Fraction(6000)
    )
    assert db_test.resolve_pair(1,2) == -2000

    db_test.insert_split(
        desc="Test 2",
        payer=1,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.SHARES,
        split_variation=[1,1,1,1,1],
        amount=Fraction(5000)
    )
    assert db_test.resolve_pair(1,2) == -3000

    db_test.insert_split(
        desc="Test 3",
        payer=2,
        list_of_payee=[1,2,3,4,5],
        split_type=SplitTypeEnum.SHARES,
        split_variation=[4, 1,1,1,1],
        amount=Fraction(8000)
    )
    assert db_test.resolve_pair(1,2) == 1000

def test_db_fraction_split(db_test: MySQLServer):
    db_test.insert_split(
        desc="Test 1",
        payer=1,
        list_of_payee=[1,2,3],
        split_type=SplitTypeEnum.PERCENT,
        split_variation=[Fraction(1,2), Fraction(1,4),Fraction(1,4)],
        amount=Fraction(1000)
    )
    assert db_test.resolve_pair(1,2) == -250

    db_test.insert_split(
        desc="Test 2",
        payer=1,
        list_of_payee=[1,2,4],
        split_type=SplitTypeEnum.PERCENT,
        split_variation=[Fraction(1,4), Fraction(1,2),Fraction(1,4)],
        amount=Fraction(2000)
    )
    assert db_test.resolve_pair(1,2) == -1250
    db_test.insert_split(
        desc="Test 3",
        payer=2,
        list_of_payee=[1,2,3],
        split_type=SplitTypeEnum.PERCENT,
        split_variation=[Fraction(1,2), Fraction(1,4),Fraction(1,4)],
        amount=Fraction(4000)
    )
    assert db_test.resolve_pair(1,2) == 750
    db_test.insert_split(
        desc="Test 4",
        payer=1,
        list_of_payee=[1,2],
        split_type=SplitTypeEnum.PERCENT,
        split_variation=[Fraction(1,4), Fraction(3,4)],
        amount=Fraction(1000)
    )
    assert db_test.resolve_pair(1,2) == 0

def test_db_fetch_split(db_test: MySQLServer):
    split_1_id = db_test.insert_split(
            desc="Test 1",
            payer=1,
            list_of_payee=[1, 2, 3],
            split_type=SplitTypeEnum.EQUAL,
            split_variation=[],
            amount=Fraction(1000),
        )

    split_2_id = db_test.insert_split(
        desc="Test 2",
        payer=1,
        list_of_payee=[1, 2, 4],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[],
        amount=Fraction(2000),
    )

    fetched_1 = db_test.fetch_split(split_1_id)
    assert fetched_1 == TotalSplitRecordSQL(
        description="Test 1",
        one_who_paid=1,
        total_amount=Fraction(1000),
        one_to_pay=[1, 2, 3],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[],
    )

    fetched_2 = db_test.fetch_split(split_2_id)
    assert fetched_2 == TotalSplitRecordSQL(
        description="Test 2",
        one_who_paid=1,
        total_amount=Fraction(2000),
        one_to_pay=[1, 2, 4],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[],
    )

def test_db_check_fraction(db_test: MySQLServer):
    db_test.insert_split(
        desc="Test 1",
        payer=1,
        list_of_payee=[1,2,3],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[1, 2, 1, 1, 1,],
        amount=Fraction(1000)
    )
    # assert db_test.resolve_pair(1,2) == -2000

    db_test.insert_split(
        desc="Test 2",
        payer=1,
        list_of_payee=[1,2,4],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[1,1,1],
        amount=Fraction(2000)
    )
    assert db_test.resolve_pair(1,2) == -1000
    db_test.insert_split(
        desc="Test 3",
        payer=2,
        list_of_payee=[1,2,3],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[1,1,1],
        amount=Fraction(4000)
    )
    db_test.insert_split(
        desc="Test 4",
        payer=1,
        list_of_payee=[1,2,3],
        split_type=SplitTypeEnum.EQUAL,
        split_variation=[1,1,1],
        amount=Fraction(1000)
    )
    assert db_test.resolve_pair(1,2) == 0


def test_split_variations():
    num = 5

    amount = money(3000)

    # equal

    splits = calculate_split(amount, SplitTypeEnum.EQUAL, [1 for _ in range(num)])

    assert splits[0] == amount/num

    # percent
    splits = calculate_split(amount, SplitTypeEnum.PERCENT, [money(1)/2,money(1)/4,money(1)/4,])
    assert splits[0] == 1500
    assert splits[1] == 750

    # Shares

    splits = calculate_split(amount, SplitTypeEnum.SHARES, [1, 2, 1])

    assert splits[1] == 1500
    assert splits[0] == 750

    splits = calculate_split(amount, SplitTypeEnum.FLAT, [1000, 0])

    assert splits[0] == 2000
    assert splits[1] == 1000
    
