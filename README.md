# Spite-Wise

I recently learnt that a famous app a while back has a paid plan for normal use case, which infuriated me. So, here, an open source alternative to track payments between people, to be used as a discord bot


# Capacities

These are the capacities planned; they probably have not yet been coded in yet

- Splits:
  - Using a few interfaces, a `split` can be made. It has the following
    - A payer: The person who initially paid the amount
    - A list of payees: The people who owe the payer
    - An Amount: that needs to be paid
    - A description: What (when) the payments happened.
  - The ability to modify prior splits
  - Multiple types of splitting:
    - Equal
    - Unequal
    - Percentage
    - Shares
    - Flat
- Resolve:
  - Give a short summary of who owes who money
    - If you owe someone, it will generate the upi link that you can click and pay the exact amount.

## Internal Representation

With a little bit of thought and discussion with @ohno_i_do_not_know_his_github_account, I have decided the following structure.

There are 2 tables in the database.
### MegaSplit
- SplitID (PRIMARYKEY)
- Description
- Payer
- Amount

Naturally, this cannot be used alone. It is highly tied to the second database. This one handles the SplitID and the description. When people want to modify the split, this is where the important data resides

### IndividualTransaction
- SplitID
- Payer
- Payee
- SplitAmount
- SplitType

When the MegaSplit is made, we need to additionally add multiple rows into the IndividualTransactions. 
If a split is modified, the Spli
