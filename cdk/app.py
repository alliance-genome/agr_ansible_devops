#!/usr/bin/env python3
import aws_cdk as cdk

from stacks.amplify_alert_stack import AmplifyAlertStack
from stacks.cognito_session_stack import CognitoSessionStack
from stacks.sg_alert_stack import SgAlertStack

app = cdk.App()
SgAlertStack(app, "AgrSgAlertStack",
    env=cdk.Environment(account="100225593120", region="us-east-1"),
)
AmplifyAlertStack(app, "AgrAmplifyAlertStack",
    env=cdk.Environment(account="100225593120", region="us-east-1"),
)
CognitoSessionStack(app, "AgrCognitoSessionStack",
    env=cdk.Environment(account="100225593120", region="us-east-1"),
)

app.synth()
