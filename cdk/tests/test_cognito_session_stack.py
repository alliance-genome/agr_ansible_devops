"""Unit tests for CognitoSessionStack (KANBAN-2244)."""

import aws_cdk as cdk
from aws_cdk.assertions import Template

from stacks.cognito_session_stack import (
    ALLIANCE_USER_POOL_ID,
    MAX_TOKEN_SESSIONS_PER_USER,
    SSO_CLIENTS,
    SSO_MAX_VALIDITY_MINUTES,
    TEXTPRESSO_SSO_CLIENTS,
    TEXTPRESSO_USER_POOL_ID,
    CognitoSessionStack,
)


def _synth_template() -> dict:
    app = cdk.App()
    stack = CognitoSessionStack(
        app,
        "AgrCognitoSessionStack",
        env=cdk.Environment(account="100225593120", region="us-east-1"),
    )
    return Template.from_stack(stack).to_json()


def test_pool_session_attachments_enabled():
    template = _synth_template()
    resources = template["Resources"]
    pool_attachments = {
        res["Properties"]["UserPoolId"]: res
        for res in resources.values()
        if res["Type"] == "AWS::Cognito::UserPoolSessionConfigurationAttachment"
    }
    assert set(pool_attachments.keys()) == {ALLIANCE_USER_POOL_ID, TEXTPRESSO_USER_POOL_ID}
    for pool_id, pool_res in pool_attachments.items():
        assert pool_res["Properties"] == {
            "UserPoolId": pool_id,
            "UserSessionTracking": "ENABLED",
            "TokenSession": {"MaxPerUser": MAX_TOKEN_SESSIONS_PER_USER},
        }


def test_all_browser_clients_have_30d_sso_and_depend_on_their_pool():
    template = _synth_template()
    resources = template["Resources"]
    pool_logical_ids = {
        res["Properties"]["UserPoolId"]: lid
        for lid, res in resources.items()
        if res["Type"] == "AWS::Cognito::UserPoolSessionConfigurationAttachment"
    }
    client_attachments = [
        res
        for res in resources.values()
        if res["Type"] == "AWS::Cognito::UserPoolClientSessionConfigurationAttachment"
    ]
    expected_pairs = {
        (ALLIANCE_USER_POOL_ID, cid) for _, cid, _ in SSO_CLIENTS
    } | {
        (TEXTPRESSO_USER_POOL_ID, cid) for _, cid, _ in TEXTPRESSO_SSO_CLIENTS
    }
    assert len(client_attachments) == len(expected_pairs)
    configured_pairs = {
        (res["Properties"]["UserPoolId"], res["Properties"]["ClientId"])
        for res in client_attachments
    }
    assert configured_pairs == expected_pairs

    for res in client_attachments:
        pool_id = res["Properties"]["UserPoolId"]
        assert res["Properties"]["SSOSession"] == {"MaxValidityMinutes": SSO_MAX_VALIDITY_MINUTES}
        assert pool_logical_ids[pool_id] in res.get("DependsOn", [])
