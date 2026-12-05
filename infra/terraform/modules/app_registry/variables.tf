variable "name" {
  description = "ECR repository name for the API image."
  type        = string
  default     = "edgarqa-api"
}

variable "keep_images" {
  description = "How many images to keep; older ones expire."
  type        = number
  default     = 10
}
