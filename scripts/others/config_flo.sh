#!/bin/bash

cp -f ~/dev/avalon/deploy/blueprints/user.flo/agents.yaml ~/.avalon/agents.yaml
cp -f ~/dev/avalon/deploy/blueprints/user.flo/avatars.yaml ~/.avalon/avatars.yaml
cp -f ~/dev/avalon/deploy/blueprints/user.flo/config.yaml ~/.avalon/config.yaml
cp -f ~/dev/avalon/deploy/blueprints/user.flo/models.yaml ~/.avalon/models.yaml
# cp -f ~/dev/avalon/deploy/blueprints/user.flo/user-settings.yaml ~/.avalon/user-settings.yaml
cp -f ~/dev/avalon/deploy/blueprints/user.flo/workflows.yaml ~/.avalon/workflows.yaml
cp -f -r ~/dev/avalon/deploy/blueprints/user.flo/agents ~/.avalon/
cp -f -r ~/dev/avalon/deploy/blueprints/user.flo/assets ~/.avalon/
cp -f -r ~/dev/avalon/deploy/blueprints/user.flo/avatars ~/.avalon/
cp -f -r ~/dev/avalon/deploy/blueprints/user.flo/user ~/.avalon/
