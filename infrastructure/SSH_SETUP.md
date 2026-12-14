# SSH Key Setup for EC2 Instance

## SSH Key Generated

Your SSH key pair has been successfully generated:

- **Private Key**: `~/.ssh/keystoneliving-vectordb` (C:\Users\Leapfrog\.ssh\keystoneliving-vectordb)
- **Public Key**: `~/.ssh/keystoneliving-vectordb.pub`

## Import the Key to AWS

You need to import this public key to AWS EC2:

### Option 1: Using AWS Console

1. Go to [EC2 Console - Key Pairs](https://console.aws.amazon.com/ec2/v2/home#KeyPairs)
2. Click **Actions** → **Import key pair**
3. Name: `keystoneliving-vectordb`
4. Copy the public key content and paste it
5. Click **Import key pair**

### Option 2: Using AWS CLI

```bash
aws ec2 import-key-pair \
  --key-name "keystoneliving-vectordb" \
  --public-key-material fileb://~/.ssh/keystoneliving-vectordb.pub \
  --region eu-central-1
```

## Update Terraform Configuration

After importing the key to AWS, update your `terraform.tfvars`:

```hcl
ec2_key_name = "keystoneliving-vectordb"
```

Or set the variable during terraform apply:

```bash
terraform apply -var="ec2_key_name=keystoneliving-vectordb"
```

## Connect to EC2 Instance

Once your EC2 instance is deployed via Terraform, connect using:

```bash
ssh -i ~/.ssh/keystoneliving-vectordb ec2-user@<EC2_PUBLIC_IP>
```

Replace `<EC2_PUBLIC_IP>` with the actual public IP from terraform output.

## Public Key Content

Your public key (to copy for AWS import):

```
ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQCTVFi/1wFnnscEbXoTtgFWNLzwVE2vORsALlVGW30nhSLvpQcEt7vp78yUpJNhowsZSSM3Z8eKRHvB1EdTTkJ0pdP5zMnaWxqWa3hKUf8LeKzaBlFgOZMTh7lghfHzIqZPgFJaWzTFQKZdLwHd6YFV+rig0k2g42g8wx36qkfsQqaGcEkRWm+8KmqrGCejkB1t71V8Idd669BRPAR4OvCcl/IpZ/HghfNEGLHfhpMTHu2aylYEsGMQdBquZp/U3hQG4g6wFUhiAoF5jStDGS0bJ6Eh5Ik/3y+a5pbz9vwCIsHfNZTWaBqLEgrOPXFonyYPrs1VO9FDKLPppK8cU3RbAoP4T6NEkChMI411hAcYUAiEEJkMOQY4AJz2jbau09i5Llg6FdgeJOW7vGdYhKakYfgqH1snzgrjtrdefQJ3BK1NX3Fe6BP225b6wCMC4rVi6QnbQPgWqeBG042eQfjXSuS9gF45Ed0eVeY0298rDrHmKKQdsgP8XWaPpyJrk1LXATqn1efl4itgstdhSvJnlKDuyCXDMEL6SujRhfwF77wjBTI/tHs9VN9KKryJbxF/dfx6FQ6zKWokwhkfIPbWwcpakMexZO27GaIJln8CKIYbAsLvTspptEYr8ctXae64WKGNvEKSOw/x/ZyHHZijhvARQFYSzIGh71I6zX2sdw== KeystoneLiving Vector DB
```

## Security Notes

1. **Never share your private key** (`keystoneliving-vectordb`)
2. The private key is stored securely with restricted permissions
3. Only the public key needs to be uploaded to AWS
4. Consider restricting the `admin_cidr` variable in terraform to your specific IP address

## Troubleshooting

### Permission denied (publickey)
```bash
# Fix key permissions
chmod 600 ~/.ssh/keystoneliving-vectordb
```

### Connection timeout
- Verify the security group allows SSH (port 22) from your IP
- Check the instance is running
- Verify you're using the correct IP address

### Wrong key
- Ensure you imported the correct public key to AWS
- Verify the key name matches in Terraform configuration
