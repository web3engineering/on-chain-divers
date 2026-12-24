"""The same grid as heat_leader.py, for the validator that led the four slots just BEFORE the
block with the create. A create sent near the end of one leader's slots reaches the next
leader too, so a leak at a validator would also show here.
"""

import ocd
from heat_leader import heat

ocd.show(heat("previous"))
