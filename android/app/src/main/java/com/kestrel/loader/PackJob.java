package com.kestrel.loader;

import java.io.File;

/** State of one pack task. There is one job per game id. */
final class PackJob {
    final StringBuilder log = new StringBuilder();
    volatile boolean cancelled;
    volatile long lastOutput;
    volatile Process proc;
    File dir;
    File zip;
    String entry;
}
