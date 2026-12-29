package com.kestrel.loader;

import java.io.File;

final class PackJob {
    final StringBuilder log = new StringBuilder();
    volatile boolean cancelled;
    volatile long lastOutput;
    volatile Process proc;
    File dir;
    File blob;
    File wrap;
    File stageRoot;
    String entry;
}
