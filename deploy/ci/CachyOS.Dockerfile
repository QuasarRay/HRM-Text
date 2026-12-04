FROM cachyos/cachyos:latest

# Exec-form bootstrap: no Bash or shell-script RUN instructions.
RUN ["pacman", "-Syu", "--noconfirm"]
RUN ["pacman", "-S", "--needed", "--noconfirm", "ansible", "git", "git-lfs", "python", "uv", "nodejs", "npm", "pnpm", "ca-certificates", "curl"]
RUN ["ansible-galaxy", "collection", "install", "community.general"]

WORKDIR /workspace
CMD ["ansible-playbook", "--version"]
