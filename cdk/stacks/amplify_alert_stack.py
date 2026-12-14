import json

from aws_cdk import (
	Stack,
	Duration,
	Tags,
	aws_events as events,
	aws_events_targets as targets,
	aws_lambda as lambda_,
	aws_secretsmanager as secretsmanager,
)
from constructs import Construct


LAMBDA_CODE = """\
import json, os, urllib.request
import boto3

APPS = json.loads(os.environ["WATCHED_APPS"])

def handler(event, context):
	detail = event.get("detail", {})
	user = detail.get("userIdentity", {})
	arn = user.get("arn", "")

	if detail.get("readOnly") or ("cdk-" in arn and "cfn-exec-role" in arn) or user.get("invokedBy") == "cloudformation.amazonaws.com":
		return

	params = detail.get("requestParameters") or {}
	target = params.get("appId") or params.get("resourceArn") or ""
	app_id = next((a for a in APPS if a in target), None)
	if not app_id:
		return

	username = user.get("userName") or user.get("sessionContext", {}).get("sessionIssuer", {}).get("userName") or arn or "unknown"
	branch = params.get("branchName")
	app = f"{APPS[app_id]} (`{app_id}`)" + (f" branch `{branch}`" if branch else "")

	text = (
		f":rotating_light: *Manual change to UI Amplify app*\\n"
		f">:no_entry: *Do not modify the UI Amplify apps manually. Changes must be made in the `agr_ui` repo (`cdk/`) and deployed via CDK, otherwise they will be overwritten or lost on the next deploy.*\\n"
		f">\\n"
		f">*App:* {app}\\n"
		f">*Action:* `{detail.get('eventName', 'unknown')}`\\n"
		f">*User:* `{username}`\\n"
		f">*Time:* {detail.get('eventTime', 'unknown')}\\n"
		f">\\n"
		f">_Please make the same change in agr_ui CDK so the code matches what is deployed._"
	)

	webhook_url = boto3.client("secretsmanager").get_secret_value(SecretId=os.environ["WEBHOOK_SECRET_NAME"])["SecretString"]
	payload = json.dumps({"channel": "#devops", "username": "AWS Amplify Alert", "text": text}).encode()
	req = urllib.request.Request(webhook_url, data=payload, headers={"Content-Type": "application/json"})
	urllib.request.urlopen(req)
"""


class AmplifyAlertStack(Stack):

	def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
		super().__init__(scope, construct_id, **kwargs)

		Tags.of(self).add("Team", "devops")
		Tags.of(self).add("Project", "incident-response")

		watched_apps = {
			"d1mrdtdifcvuyq": "agr-ui-stage",
			"d2gpi6pscvhc6j": "agr-ui-production",
		}
		webhook_secret_name = "agr/slack/devops-webhook-url"

		secret = secretsmanager.Secret.from_secret_name_v2(
			self, "SlackWebhookSecret", webhook_secret_name,
		)

		fn = lambda_.Function(self, "AmplifyAlertFunction",
			runtime=lambda_.Runtime.PYTHON_3_12,
			handler="index.handler",
			code=lambda_.Code.from_inline(LAMBDA_CODE),
			timeout=Duration.seconds(15),
			environment={
				"WEBHOOK_SECRET_NAME": webhook_secret_name,
				"WATCHED_APPS": json.dumps(watched_apps),
			},
			description="Alerts #devops on manual (non-CDK) changes to the UI Amplify apps",
		)
		secret.grant_read(fn)

		rule = events.Rule(self, "AmplifyManualChangeRule",
			rule_name="agr-ui-amplify-manual-change-alert",
			description="Alert when the UI Amplify apps are modified outside of CDK",
			event_pattern=events.EventPattern(
				source=["aws.amplify"],
				detail_type=["AWS API Call via CloudTrail"],
				detail={
					"eventSource": ["amplify.amazonaws.com"],
					"eventName": events.Match.anything_but(
						"GenerateAccessLogs",
						"StartJob",
						"StopJob",
						"CreateDeployment",
						"StartDeployment",
						"AssociateWebACL",
						"DisassociateWebACL",
					),
				},
			),
		)

		rule.add_target(targets.LambdaFunction(fn))
