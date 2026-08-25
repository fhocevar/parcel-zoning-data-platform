import pytest
from app.domain import is_residential
@pytest.mark.parametrize('code,name,expected',[('R1',None,True),('R-1',None,True),('RM',None,True),(None,'Residential',True),(None,'Residential — Single Family',True),('B2','Business',False),('B2/R5','Mixed Use',False),(None,None,False)])
def test_residential_rule_exactly_matches_spec(code,name,expected):assert is_residential(code,name) is expected
