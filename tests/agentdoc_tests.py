"""The agent tools page (app/web/docs/agent-tools.md) is made from the tools themselves: it must match them. Imported by
tests/run.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_agent_tools_page_lists_every_tool():
    """Every tool a coding agent has is on the Agent tools page, described as the code describes it. When this fails,
    a tool was added or changed: run `py -3 app/agentdoc.py` and commit the page."""
    import agentdoc
    import mcpserver
    with open(agentdoc.PAGE, encoding='utf-8') as fh:
        page = fh.read()
    for t in mcpserver.TOOLS:
        assert '`%s`' % t['name'] in page, 'not on the page: ' + t['name']
    assert page == agentdoc.render(), 'the page is out of date: run py -3 app/agentdoc.py'
    assert '%d tools.' % len(mcpserver.TOOLS) in page
