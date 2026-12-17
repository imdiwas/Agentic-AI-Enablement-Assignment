#!/bin/bash
# Import SSH public key to AWS EC2

set -e

KEY_NAME="keystoneliving-vectordb"
PUBLIC_KEY_PATH="$HOME/.ssh/${KEY_NAME}.pub"
REGION="${AWS_REGION:-eu-central-1}"

echo "========================================"
echo "AWS EC2 SSH Key Import"
echo "========================================"
echo ""

# Check if public key exists
if [ ! -f "$PUBLIC_KEY_PATH" ]; then
    echo "Error: Public key not found at: $PUBLIC_KEY_PATH"
    exit 1
fi

echo "Public key found: $PUBLIC_KEY_PATH"
echo "Key name: $KEY_NAME"
echo "Region: $REGION"
echo ""

# Check if key already exists in AWS
echo "Checking if key already exists in AWS..."
if aws ec2 describe-key-pairs --key-names "$KEY_NAME" --region "$REGION" &>/dev/null; then
    echo ""
    echo "⚠️  Key '$KEY_NAME' already exists in AWS!"
    read -p "Do you want to delete and reimport it? (y/N): " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Deleting existing key..."
        aws ec2 delete-key-pair --key-name "$KEY_NAME" --region "$REGION"
        echo "✓ Existing key deleted"
    else
        echo "Skipping import. Using existing key."
        exit 0
    fi
fi

# Import the key
echo ""
echo "Importing SSH key to AWS..."
aws ec2 import-key-pair \
    --key-name "$KEY_NAME" \
    --public-key-material "fileb://$PUBLIC_KEY_PATH" \
    --tag-specifications 'ResourceType=key-pair,Tags=[{Key=Name,Value=keystoneliving-vectordb},{Key=Creator,Value=Diwas},{Key=Project,Value="Diwas Keystone Living"}]' \
    --region "$REGION"

echo ""
echo "✓ SSH key imported successfully!"
echo ""
echo "Next steps:"
echo "1. Update terraform.tfvars with: ec2_key_name = \"$KEY_NAME\""
echo "2. Run: cd terraform && terraform apply"
echo "3. Connect with: ssh -i ~/.ssh/$KEY_NAME ec2-user@<EC2_IP>"
