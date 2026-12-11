### Try locally

### Identify ROS2 configuration

While the application is running:

```
ros2 topic list -t
ros2 topic info /topic_name --verbose
echo $ROS_DOMAIN_ID
echo $RMW_IMPLEMENTATION
ros2 doctor --report
```


### Verify that it supports Zenoh

```
for image in arm-ik-demo arm-ik-demo-real; do
    docker run --rm --entrypoint bash "$image" \
        -c 'source /opt/ros/jazzy/setup.bash &&
            ros2 pkg list | grep rmw_zenoh'
done
```

If it does not, add this to the dockerfile

```
RUN apt-get update && \
    apt-get install -y ros-jazzy-rmw-zenoh-cpp
```    

### Make images available

arm-ik-demo

### **3. Configure the pipeline**

- Set topic mappings.
- Set the remote image name.

### **4. Try on EXPECA**
