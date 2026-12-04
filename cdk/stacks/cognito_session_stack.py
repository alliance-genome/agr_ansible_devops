"""Cognito native session tracking & 30-day SSO policy for AllianceGenomeResources."""

from aws_cdk import CfnOutput, CfnResource, Stack
from constructs import Construct

ALLIANCE_USER_POOL_ID = "us-east-1_d3eK6SYpI"
TEXTPRESSO_USER_POOL_ID = "us-east-1_Wiw1ZWjlc"
MAX_TOKEN_SESSIONS_PER_USER = 50
SSO_MAX_VALIDITY_MINUTES = 43200  # 30 days

# All active browser / federation OAuth app clients on AllianceGenomeResources (us-east-1_d3eK6SYpI).
# Managed as attachment resources so existing client ownership (including Cognito3Stack's
# textpresso-federation client and agr-ui-stage's stage client) stays decoupled.
# WARNING: Do not rename logical_suffix entries in-place — CFN create-before-delete would
# reset the live client SSO config back to 60m during the delete phase.
SSO_CLIENTS: tuple[tuple[str, str, str], ...] = (
    ("StageEdge", "u35oei0b4fgj5u8nmjh7o7gfp", "stage.alliancegenome.org"),
    ("ModelPreview", "56524r4i288s571crgr4fpd2ao", "model-preview.alliancegenome.org"),
    ("ReleaseTesting", "1p15d0odt1mppmoveb2s6v0g2l", "testing.alliancegenome.org"),
    ("LogViewer", "7fgjt2lh2775f4gbohqrjc7fb3", "logs.alliancegenome.org"),
    ("CurationUI", "28hmqobfq1jnp4abm1c5l0bb5j", "curation / alpha-curation / beta-curation"),
    ("AiCuration", "3p5ksabhqbjc9fh3ea8ckd67q", "ai-curation / ai-curation-dev / trace-review"),
    ("BenchmarkPortalProd", "2cde88o5i6gl2c65hp1uhc05eo", "benchmark-curation.alliancegenome.org"),
    ("BenchmarkPortalDev", "7fjbh0leu3lpuoglle4ufkphcr", "benchmark-curation-dev.alliancegenome.org"),
    ("LiteratureUI", "63l8j1s58ph8cadkq4aoma6nd5", "literature / stage-literature UI"),
    ("LiteratureService", "6mg5bctf1r5lmsk992rkfep0sl", "literature / stage-literature service"),
    ("TextpressoFederation", "1e41i9nnp92emk080c85d730kc", "Textpresso OIDC federation"),
)

# Browser app client on Textpresso Users (us-east-1_Wiw1ZWjlc), decoupled from Cognito3Stack.
TEXTPRESSO_SSO_CLIENTS: tuple[tuple[str, str, str], ...] = (
    ("TextpressoAlb", "6u26ce6pe5sc8a52jqmjn65qlg", "wb-textpresso / sgd-textpresso ALB"),
)


class CognitoSessionStack(Stack):
    """Enables Cognito native session tracking and 30-day SSO reuse for Alliance apps."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        pool_session = self._attach_pool_and_clients(
            pool_logical_id="AllianceUserPoolSessionConfig",
            user_pool_id=ALLIANCE_USER_POOL_ID,
            clients=SSO_CLIENTS,
        )
        self._attach_pool_and_clients(
            pool_logical_id="TextpressoUserPoolSessionConfig",
            user_pool_id=TEXTPRESSO_USER_POOL_ID,
            clients=TEXTPRESSO_SSO_CLIENTS,
        )

        CfnOutput(self, "UserPoolId", value=ALLIANCE_USER_POOL_ID)
        CfnOutput(self, "TextpressoUserPoolId", value=TEXTPRESSO_USER_POOL_ID)
        CfnOutput(self, "SsoValidityDays", value=str(SSO_MAX_VALIDITY_MINUTES // 1440))

    def _attach_pool_and_clients(
        self,
        *,
        pool_logical_id: str,
        user_pool_id: str,
        clients: tuple[tuple[str, str, str], ...],
    ) -> CfnResource:
        pool_session = CfnResource(
            self,
            pool_logical_id,
            type="AWS::Cognito::UserPoolSessionConfigurationAttachment",
            properties={
                "UserPoolId": user_pool_id,
                "UserSessionTracking": "ENABLED",
                "TokenSession": {
                    "MaxPerUser": MAX_TOKEN_SESSIONS_PER_USER,
                },
            },
        )

        for logical_suffix, client_id, _description in clients:
            client_session = CfnResource(
                self,
                f"ClientSso{logical_suffix}",
                type="AWS::Cognito::UserPoolClientSessionConfigurationAttachment",
                properties={
                    "UserPoolId": user_pool_id,
                    "ClientId": client_id,
                    "SSOSession": {
                        "MaxValidityMinutes": SSO_MAX_VALIDITY_MINUTES,
                    },
                },
            )
            client_session.add_resource_dependency(pool_session)

        return pool_session
