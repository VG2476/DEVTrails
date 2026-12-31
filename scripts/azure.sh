#!/bin/sh
# Runs GigKavach on one small Azure server. It costs student credit only while it is on.
#   azure.sh price | create | deploy | start | stop | status | backup | ssh | delete
# Settings (or edit here): AZ_REGION, AZ_SIZE, AZ_NAME (part of the web address), WEBSITE (the Vercel address)
set -eu
cd "$(dirname "$0")/.."
GROUP=gigkavach; VM=gigkavach; ROLE="GigKavach switch-off"; KEY=$HOME/.ssh/gigkavach_azure
# Student accounts may only use a few regions. Hyderabad is the one in India, and this is the only size there that is both allowed and has a public price.
REGION=${AZ_REGION:-indiasouthcentral}; SIZE=${AZ_SIZE:-Standard_E2as_v4}; NAME=${AZ_NAME:-gigkavach-demo}
WEBSITE=${WEBSITE:-https://gigkavach-live.vercel.app}
HOST="$NAME.$REGION.cloudapp.azure.com"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$HOME/.ssh/gigkavach_azure_hosts -o ConnectTimeout=10"
sure() { printf '%s Type yes to continue: ' "$1"; read -r a; [ "$a" = yes ] || exit 1; }
state() { az vm get-instance-view -g $GROUP -n $VM --query "instanceView.statuses[1].displayStatus" -o tsv; }
healthy() { curl -sSf --retry 40 --retry-delay 5 --retry-all-errors "https://$HOST/api/v1/health" 2>/dev/null || { echo "The server doesn't answer. Look at: azure.sh ssh"; exit 1; }; echo; }
# SSH is open only to the network this script runs on, which changes from place to place.
allow_me() {
  me=$(curl -sSf https://api.ipify.org)
  az network nsg rule create -g $GROUP --nsg-name ${VM}NSG -n ssh-me --priority 110 --destination-port-ranges 22 --source-address-prefixes "$me" --access Allow --protocol Tcp -o none
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do $SSH "azureuser@$HOST" true 2>/dev/null && return; sleep 10; done
  echo "Can't reach the server over SSH."; exit 1
}
case "${1:-}" in
  price)
    curl -sG https://prices.azure.com/api/retail/prices --data-urlencode "\$filter=armRegionName eq '$REGION' and armSkuName eq '$SIZE' and priceType eq 'Consumption'" |
      python3 -c "import json,sys; [print(i['productName'], i['skuName'], '$%.4f an hour' % i['retailPrice']) for i in json.load(sys.stdin)['Items'] if 'Windows' not in i['productName'] and 'Spot' not in i['skuName'] and 'Low' not in i['skuName']]" ;;
  create)
    sure "This creates a $SIZE server in $REGION, charged while it is on (see: azure.sh price)."
    [ -f "$KEY" ] || ssh-keygen -q -t ed25519 -N '' -C gigkavach -f "$KEY"
    az group create -n $GROUP -l "$REGION" -o none
    az vm create -g $GROUP -n $VM --image Ubuntu2404 --size "$SIZE" --admin-username azureuser --ssh-key-values "$KEY.pub" --public-ip-address-dns-name "$NAME" \
      --public-ip-sku Standard --os-disk-size-gb 32 --storage-sku StandardSSD_LRS --nsg-rule NONE --assign-identity '[system]' --custom-data scripts/azure-init.yml -o none
    az network nsg rule create -g $GROUP --nsg-name ${VM}NSG -n web --priority 100 --destination-port-ranges 80 443 --access Allow --protocol Tcp -o none
    # Safety net: the server switches itself off every night (scripts/azure-init.yml). This lets it do that, and nothing else.
    scope=$(az group show -n $GROUP --query id -o tsv)
    az role definition create --role-definition "{\"Name\":\"$ROLE\",\"Description\":\"Lets the server switch itself off\",\"Actions\":[\"Microsoft.Compute/virtualMachines/deallocate/action\"],\"AssignableScopes\":[\"$scope\"]}" -o none
    who=$(az vm show -g $GROUP -n $VM --query identity.principalId -o tsv); given=
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do # Azure needs a moment to know a new role
      az role assignment create --assignee-object-id "$who" --assignee-principal-type ServicePrincipal --role "$ROLE" --scope "$scope" -o none 2>/dev/null && { given=yes; break; }; sleep 10
    done
    [ -n "$given" ] || echo "WARNING: the nightly switch-off could not be set up. Always run azure.sh stop."
    echo "Created $HOST. Next: azure.sh deploy" ;;
  deploy)
    sure "This copies the project to $HOST and makes it public."
    allow_me
    $SSH "azureuser@$HOST" 'cloud-init status --wait >/dev/null; mkdir -p gigkavach'
    rsync -az --delete --exclude .git --exclude '.env' --exclude '.env.local' --exclude '*.pem' --exclude .vercel --exclude backups --exclude node_modules --exclude dist -e "$SSH" ./ "azureuser@$HOST:gigkavach/"
    $SSH "azureuser@$HOST" "cd gigkavach && sh scripts/setup.sh --env-only && for kv in APP_ENV=public WEB_BIND=0.0.0.0 WEB_PORT=80 SITE_ADDRESS=$HOST PUBLIC_WEB_URL=$WEBSITE ALLOWED_ORIGINS=$WEBSITE,https://$HOST COMPOSE_FILE=docker-compose.yml:docker-compose.public.yml; do k=\${kv%%=*}; grep -v \"^\$k=\" .env > .env.new; echo \"\$kv\" >> .env.new; cat .env.new > .env; rm .env.new; done && sh scripts/setup.sh"
    healthy ;;
  start)
    az vm start -g $GROUP -n $VM -o none; allow_me; healthy
    # The demo data is about "today", so it is made afresh each time. The scheduler checks every area when it starts, so live scores are back at once.
    $SSH "azureuser@$HOST" 'cd gigkavach && docker compose exec -T api-1 python -m db.seed --reset && docker compose restart scheduler-1 scheduler-2 2>/dev/null'
    echo "On, with fresh demo data. Remember: azure.sh stop" ;;
  stop) az vm deallocate -g $GROUP -n $VM -o none; state ;;
  status) state ;;
  backup) allow_me; mkdir -p backups/server; rsync -az -e "$SSH" "azureuser@$HOST:gigkavach/backups/" backups/server/; ls -1t backups/server | head -3 ;;
  ssh) shift; allow_me; exec $SSH "azureuser@$HOST" "$@" ;;
  delete)
    sure "This permanently deletes the server and all data on it."
    scope=$(az group show -n $GROUP --query id -o tsv)
    az role assignment delete --role "$ROLE" --scope "$scope" -o none; az role definition delete --name "$ROLE" --scope "$scope" -o none
    az group delete -n $GROUP --yes ;;
  *) sed -n '2,5p' "$0" ;;
esac
