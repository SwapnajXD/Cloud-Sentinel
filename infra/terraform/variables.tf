variable "region" {
  description = "AWS deployment region."
  type        = string
  default     = "us-east-1"
}

variable "name" {
  description = "Resource name prefix."
  type        = string
  default     = "cloud-sentinel"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,29}$", var.name))
    error_message = "Use 3–30 lowercase letters, digits or hyphens, starting with a letter."
  }
}

variable "instance_type" {
  description = "EC2 size for the Compose stack."
  type        = string
  default     = "t3.medium"
}

variable "alert_email" {
  description = "Optional SNS email subscriber for EC2 status-check alarms."
  type        = string
  default     = ""
}

variable "enable_direct_scan" {
  description = "Allow the host instance role to perform the same read-only account checks as the application scan role."
  type        = bool
  default     = false
}
