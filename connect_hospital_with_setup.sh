#!/bin/bash

# Hardcoded directories (Update to your local paths)
BASE_DIR="/path/to/your/cyberlab/cluster"
ARTIFACTS_DIR="$BASE_DIR/artifacts"
CONFIG_FILE="$HOME/.cyberlab_connection_config"

# Automate artifact setup
echo "🔄 Checking artifact setup..."


# Check for zip files
for zip_file in "$ARTIFACTS_DIR"/*.zip; do
    if [[ -f "$zip_file" ]]; then
        echo "📦 Found zip file: $(basename "$zip_file")"
        echo "📂 Extracting zip..."
        # Force overwrite (-o)
        if unzip -o "$zip_file" -d "$ARTIFACTS_DIR" >/dev/null; then
             echo "✅ Zip extracted successfully."
        else
             echo "❌ Zip extraction failed."
        fi
    fi
done

# Check for tar.gz
if [[ -f "$ARTIFACTS_DIR/cluster.tar.gz" ]]; then
    echo "📦 Found cluster.tar.gz"
    echo "📂 Extracting tarball..."
    # Tell tar to overwrite without prompting
    if tar -xzf "$ARTIFACTS_DIR/cluster.tar.gz" -C "$ARTIFACTS_DIR" --overwrite; then
        echo "✅ Tarball extracted successfully."
        # Update timestamps so script knows they're fresh
        find "$ARTIFACTS_DIR" -type f -exec touch {} +
    else
        echo "❌ Tarball extraction failed."
    fi
fi

# 2. Locate keys and Set permissions (ALWAYS do this to be safe)
if [[ -d "$ARTIFACTS_DIR/artifacts" ]]; then
    KEYS_DIR="$ARTIFACTS_DIR/artifacts"
elif [[ -d "$ARTIFACTS_DIR" ]]; then
    KEYS_DIR="$ARTIFACTS_DIR"
else
    echo "❌ Error: Artifacts directory not found at $ARTIFACTS_DIR"
    echo "   Please ensure you have downloaded the artifacts zip or tar.gz file."
    exit 1
fi

echo "🔒 Setting 600 permissions on keys in $KEYS_DIR..."
chmod 600 "$KEYS_DIR"/*.pem 2>/dev/null || true

# Function to load saved IPs from config file
load_saved_ips() {
    if [[ -f "$CONFIG_FILE" ]]; then
        source "$CONFIG_FILE"
    fi
    # Set defaults if not loaded from config
    JUMPBOX_IP=${JUMPBOX_IP:-12.34.56.78}
    HOSPITAL_MASTER_IP=${HOSPITAL_MASTER_IP:-10.0.0.5}
}

# Function to save IPs to config file
save_ips() {
    cat > "$CONFIG_FILE" << EOF
JUMPBOX_IP=$JUMPBOX_IP
HOSPITAL_MASTER_IP=$HOSPITAL_MASTER_IP
EOF
}

# Load previously saved IPs (if any)
load_saved_ips

# Prompt for Jumpbox IP
read -p "🌐 Enter Jumpbox IP [last used: $JUMPBOX_IP]: " INPUT_JUMPBOX_IP
JUMPBOX_IP=${INPUT_JUMPBOX_IP:-$JUMPBOX_IP}

# Prompt for Hospital Master IP
read -p "🏥 Enter Hospital Master IP [last used: $HOSPITAL_MASTER_IP]: " INPUT_HOSPITAL_MASTER_IP
HOSPITAL_MASTER_IP=${INPUT_HOSPITAL_MASTER_IP:-$HOSPITAL_MASTER_IP}

# Save the IPs for next time
save_ips

echo "🔗 Fetching NodePort from Kubernetes via SSH..."
# Retrieve the NodePort from the master node automatically
NODEPORT=$(ssh -i "$KEYS_DIR/cyberlab-hospital-synthetic-data-v2-key.pem" \
    -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ProxyCommand="ssh -W %h:%p -i \"$KEYS_DIR/cyberlab-jumpbox-ssh-key.pem\" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null cyberlab-user@$JUMPBOX_IP" \
    ec2-user@$HOSPITAL_MASTER_IP "kubectl get services -n applications -o go-template='{{range .items}}{{range.spec.ports}}{{if .nodePort}}{{if eq .name \"http\"}}{{.nodePort}}{{end}}{{end}}{{end}}{{end}}'")

# Clean up any whitespace/newlines from the extracted NODEPORT
NODEPORT=$(echo "$NODEPORT" | tr -d '[:space:]')

if [ -z "$NODEPORT" ]; then
    echo "❌ Failed to retrieve NodePort from cluster. The master node might be offline or kubectl failed."
    exit 1
fi

echo "🎯 Found HTTP NodePort: $NODEPORT"
echo "🔗 Establishing Background SSH Tunnel on localhost:8888..."

# Kill any existing 8888 tunnels to prevent 'port already in use' errors
lsof -ti:8888 | xargs kill -9 2>/dev/null || true

# Establish background tunnel without opening interactive shell (-Nf)
ssh -i "$KEYS_DIR/cyberlab-hospital-synthetic-data-v2-key.pem" \
    -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    -o ProxyCommand="ssh -W %h:%p -i \"$KEYS_DIR/cyberlab-jumpbox-ssh-key.pem\" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null cyberlab-user@$JUMPBOX_IP" \
    -L 8888:$HOSPITAL_MASTER_IP:$NODEPORT \
    -Nf ec2-user@$HOSPITAL_MASTER_IP

echo "✅ Tunnel established! OpenEMR should now be accessible at http://localhost:8888"
echo "You can now run your Python API scripts."
