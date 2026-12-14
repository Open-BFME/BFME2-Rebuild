"""Compiler option environment variables that VC++ 7.1 reads implicitly (never inherited)."""

# cl.exe reads CL and _CL_ from the environment before/after command-line arguments;
# clang/gcc tools read similar variables. Strip them from every compiler environment.
OPTION_ENV = frozenset({
    "CL",
    "_CL_",
    "LINK",
    "_LINK_",
    "LIB",
    "CPATH",
    "C_INCLUDE_PATH",
    "CPLUS_INCLUDE_PATH",
    "OBJC_INCLUDE_PATH",
    "COMPILER_PATH",
})
