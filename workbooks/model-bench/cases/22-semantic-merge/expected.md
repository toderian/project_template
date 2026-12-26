# Expected: 22-semantic-merge

Git reports conflicts in `invoice.py` and `fees.py` only. The merge must also: port the late-fee fix to its new
place in `fees.py`, in cents; give gift wrap code 4 in the registry, `gifts.py` and `defaults.json`; turn the
amounts in `gifts.py` and `refunds.py` into cents. Both branches' own tests stay green without the last part.
