# VCNVME Live root shell
case $- in *i*) ;; *) return ;; esac
PS1='\[\e[1;37;41m\] ROOT \[\e[0m\] \[\e[1;31m\]\h\[\e[0m\]:\w # '
alias ls='ls --color=auto'; alias ll='ls -l'
export EDITOR=nano LESS=-R
[ -r /usr/share/bash-completion/bash_completion ] && . /usr/share/bash-completion/bash_completion
