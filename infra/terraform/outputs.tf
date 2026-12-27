output "instance_id" {
  value = aws_instance.sentinel.id
}

output "worker_principal_arn" {
  description = "Use as the trusted principal in the connected scan-role template."
  value       = aws_iam_role.host.arn
}

output "session_command" {
  value = "aws ssm start-session --region ${var.region} --target ${aws_instance.sentinel.id}"
}

output "port_forward_command" {
  value = "aws ssm start-session --region ${var.region} --target ${aws_instance.sentinel.id} --document-name AWS-StartPortForwardingSession --parameters 'portNumber=[8080],localPortNumber=[8080]'"
}

output "alarm_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "cloudwatch_log_group" {
  value = aws_cloudwatch_log_group.application.name
}
