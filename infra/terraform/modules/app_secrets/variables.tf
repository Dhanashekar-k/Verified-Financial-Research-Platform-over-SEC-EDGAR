variable "prefix" {
  description = "SSM parameter path prefix. The serving box may read everything under it."
  type        = string
  default     = "/edgarqa"
}
